"""Unified Messages plan, observed outcomes, issues and blockers (no outcome overrides)."""
import hashlib
import json
import re
import shutil
from pathlib import Path

from support.execution import execution_fields
from support.environment_scope import describe
from support.message_known_bugs import bugs_for
from support.message_scope import ACTIVE_CASES

PRIORITY = ("failed", "blocked", "skipped", "passed")


def _write(state, filename, data):
    path = state["run_dir"] / filename
    redactor = state["settings"].redactor
    text = data if isinstance(data, str) else json.dumps(redactor.clean_data(data), ensure_ascii=False, indent=2)
    path.write_text(redactor.clean(text) if isinstance(data, str) else text, encoding="utf-8")


def evidence_directory(nodeid):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", nodeid)



def report_evidence(state, nodeid):
    """Use an opaque copy when credential redaction would break an artifact path."""
    directory = evidence_directory(nodeid)
    source = state["run_dir"] / directory
    redactor = state["settings"].redactor
    if source.is_dir() and redactor.clean(directory) != directory:
        directory = "artifact-" + hashlib.sha256(nodeid.encode("utf-8")).hexdigest()
        destination = state["run_dir"] / directory
        destination.mkdir(exist_ok=True)
        # Evidence contents have already gone through the capture-time redactor.
        # Keep the originals for traceability; reports point at safe names.
        for file in source.iterdir():
            if file.is_file():
                name = redactor.clean(file.name)
                if name != file.name:
                    name = hashlib.sha256(file.name.encode("utf-8")).hexdigest() + file.suffix
                shutil.copy2(file, destination / name)
        source = destination
    files = sorted(str(p.relative_to(state["run_dir"])).replace("\\", "/")
                   for p in source.iterdir() if p.is_file()) if source.is_dir() else []
    return directory, files


def write_plan(state):
    plan = []
    for item in state["collected"]:
        plan.append({**item, "known_bugs": bugs_for(item["nodeid"]),
                     "evidence_directory": evidence_directory(item["nodeid"])})
    _write(state, "test-plan.json", {"module": "message", "environment": state["settings"].base_url,
                                     "stage": state["settings"].stage, **describe(state["settings"]),
                                     "not_applicable": state.get("environment_exclusions", []),
                                     "executions": len(plan), "tests": plan})
    lines = ["# 消息 App 本轮统一执行清单", "", f"收集到 {len(plan)} 个测试节点。", "",
             "工单仅关联具体函数。失败保持 failed；通过按实际通过记录，关联工单待人工确认回归，不自动关闭。", "",
             "|功能编号|测试节点|已提交任务|", "|---|---|---|"]
    lines += [f"|{x['case_id']}|`{x['nodeid']}`|{', '.join(b['task_id'] for b in x['known_bugs']) or '—'}|" for x in plan]
    lines += ["", "## 环境范围与前置条件", "",
              f"企业范围：{state['settings'].enterprise_scope}；普通成员账号：{len(state['settings'].ordinary_accounts)}。",
              "不适用分支不执行、不计通过；账号前置条件不足记 blocked。", ""]
    for item in state.get("environment_exclusions", []):
        lines += [f"- 不适用：`{item['nodeid']}`：{item['reason']}"]
    for item in plan:
        if item.get("prerequisite_status") == "blocked":
            lines += [f"- 阻塞：`{item['nodeid']}`：{item['prerequisite_reason']}"]
    _write(state, "test-plan.md", "\n".join(lines))


def aggregate_results(state, include_unexecuted=False):
    results = []
    for item in state["collected"]:
        phases = [r for r in state["results"] if r["nodeid"] == item["nodeid"]]
        terminal = next((r for status in PRIORITY for r in phases if r["status"] == status), None)
        if terminal is None and not include_unexecuted:
            continue
        row = dict(terminal or {**item, "status": "not_executed", "phase": None,
                               "reason": "本轮未取得测试结果，不能判为通过。"})
        row.update(duration_seconds=round(sum(r["duration_seconds"] for r in phases), 3),
                   known_bugs=bugs_for(item["nodeid"]),
                   phase_results=phases,
                   evidence_directory=evidence_directory(item["nodeid"]))
        row["evidence_directory"], row["evidence_files"] = report_evidence(state, item["nodeid"])
        if row["known_bugs"]:
            row["regression_result"] = {
                "passed": "passed_pending_bug_review",
                "failed": "failed_review_evidence",
            }.get(row["status"], "unverified")
        results.append(row)
    return results


def issue_register(state, results):
    entries = []
    for row in results:
        if row["status"] == "passed":
            continue
        category = ("cleanup" if row["phase"] == "teardown" else
                    "infrastructure" if row.get("failure_category") == "infrastructure" else
                    "precondition" if row["phase"] == "setup" else "execution")
        entries.append({"case_id": row["case_id"], "nodeid": row["nodeid"],
                        "status": row["status"], "phase": row["phase"], "category": category,
                        "reason": row["reason"], "known_bugs": row["known_bugs"],
                        "phase_results": row["phase_results"],
                        "evidence_directory": row["evidence_directory"], "evidence_files": row["evidence_files"],
                        "next_action": ("修复后复测；工单关联不代表此次失败原因已确认为同一缺陷。" if row["known_bugs"] else
                                        "检查失败证据并定位问题。" if row["status"] == "failed" else
                                        "补齐前置条件或验收方法后复测。")})
    rt = state["runtime"]
    cleanup = [x for x in (rt.cleanup if rt else []) if x.get("status") in ("cleanup_failed", "cleanup_error")]
    for item in cleanup:
        entries.append({"case_id": item.get("case", "unknown"), "nodeid": None,
                        "status": "cleanup_issue", "category": "cleanup", "phase": "teardown",
                        "reason": item, "known_bugs": [], "next_action": "根据 cleanup.json 和 data.json 核查资源；不能视为业务断言通过。"})
    return {"entries": entries, "counts": {s: sum(x["status"] == s for x in entries)
            for s in ("failed", "blocked", "skipped", "not_executed", "cleanup_issue")}}


def issues_markdown(register, partial=False):
    lines = ["# 消息 App 问题与阻塞记录", "", "状态：" + ("执行中，结果可能继续更新。" if partial else "本轮最终记录。"),
             "", f"统计：{register['counts']}", "",
             "关联已提交任务仅用于回归追踪，前置条件失败或其他失败不自动认定为该 bug 再次复现。"]
    if not register["entries"]:
        lines += ["", "当前无已记录的问题或阻塞；运行未结束时不代表全量通过。"]
    for index, entry in enumerate(register["entries"], 1):
        lines += ["", f"## {index}. {entry['case_id']} / {entry['status']}", "",
                  f"测试：`{entry.get('nodeid') or '清理账本'}`", "",
                  f"阶段：{entry['phase']}；分类：{entry['category']}", ""]
        if entry["known_bugs"]:
            lines += ["关联任务：" + "；".join(f"{b['task_id']} {b['title']}（{b['progress']}，{b['assignee']}）" for b in entry["known_bugs"]), ""]
        for phase in entry.get("phase_results", []) or [{"phase": entry["phase"], "status": entry["status"], "reason": entry["reason"]}]:
            if phase["status"] == "passed":
                continue
            reason = phase["reason"] if isinstance(phase["reason"], str) else json.dumps(phase["reason"], ensure_ascii=False)
            lines += [f"{phase['phase']} / {phase['status']}：", "", "````text", reason, "````", ""]
        lines += [entry["next_action"], ""]
        for file in entry.get("evidence_files", []):
            lines.append(f"- [{Path(file).name}]({file})")
    return "\n".join(lines)


def write_progress(state):
    register = issue_register(state, aggregate_results(state))
    _write(state, "issues.partial.json", register)
    _write(state, "issues.partial.md", issues_markdown(register, partial=True))


def write_report(session, exitstatus, state):
    rt = state["runtime"]
    collect_only = session.config.getoption("collectonly", default=False)
    results = aggregate_results(state, include_unexecuted=True)
    requirements = []
    for case in ACTIVE_CASES:
        parts = [r for r in results if r["case_id"] == case]
        status = next((s for s in (*PRIORITY, "not_executed") if any(r["status"] == s for r in parts)), "not_executed")
        # A passed sibling must not hide a node that never ran.
        if status == "passed" and any(r["status"] == "not_executed" for r in parts):
            status = "not_executed"
        requirements.append({"case_id": case, "status": status, "executions": len(parts), "scope": "named_assertions_only"})
    counts = {s: sum(x["status"] == s for x in results) for s in (*PRIORITY, "not_executed")}
    cleanup_issues = [x for x in (rt.cleanup if rt else []) if x.get("status") in ("cleanup_failed", "cleanup_error")]
    selected = session.config.getoption("case_id")
    gate = ("not_evaluated" if collect_only else
            "failed" if counts["failed"] or cleanup_issues or exitstatus not in (0, 5) else
            "blocked" if counts["blocked"] or counts["skipped"] or counts["not_executed"] or not results or
            (not selected and any(x["status"] == "not_executed" for x in requirements)) else "passed")
    fields = execution_fields(exitstatus, state.get("stop_reason"))
    if collect_only:
        fields.update(execution_status="collected_only", run_complete=False)
    register = issue_register(state, [] if collect_only else results)
    summary = {**fields, "module": "message", "environment": state["settings"].base_url,
               "stage": state["settings"].stage, **describe(state["settings"]),
               "not_applicable": state.get("environment_exclusions", []), "counts": counts, "release_gate": gate,
               "gate_scope": "selected_assertions" if selected else "implemented_assertions_with_coverage_gaps",
               "results": results, "requirements": requirements, "collected_executions": len(state["collected"]),
               "reported_executions": sum(r["status"] != "not_executed" for r in results), "pytest_exit_code": int(exitstatus),
               "coverage_note": "Passing covers named assertions only. See docs/message-automation-coverage.md.",
               "cleanup_issues": cleanup_issues, "issue_register": "issues.json"}
    for file, data in (("results.json", summary), ("events.json", rt.events if rt else []),
                       ("cleanup.json", rt.cleanup if rt else []), ("issues.json", register)):
        _write(state, file, data)
    _write(state, "issues.md", issues_markdown(register))
    lines = ["# 消息 App 自动化执行报告", "", f"环境：{summary['environment']}", f"门禁：{gate}",
             f"执行状态：{summary['execution_status']}", f"停止原因：{summary['execution_stop_reason'] or '无'}",
             f"执行结果：{counts}", "", "[本轮逐项清单](test-plan.md) · [问题和阻塞详情](issues.md)", "",
             "通过仅表示具体断言通过；not_executed 不计通过。全量覆盖边界见 docs/message-automation-coverage.md。", "",
             "|功能组|结果|节点数|", "|---|---|---|"]
    lines += [f"|{x['case_id']}|{x['status']}|{x['executions']}|" for x in requirements]
    lines += ["", "## 环境不适用分支", "",
              "单企业配置下排除的跨企业分支不计入通过数或阻塞数。"]
    lines += [f"- `{r['nodeid']}`：{r['reason']}" for r in state.get("environment_exclusions", [])]
    lines += ["", "## 逐项结果", "", "|功能|测试节点|结果|已提交任务|", "|---|---|---|---|"]
    lines += [f"|{r['case_id']}|`{r['nodeid']}`|{r['status']}|{', '.join(b['task_id'] for b in r['known_bugs']) or '—'}|" for r in results]
    lines += ["", "## 数据清理", "", "成功场景定向清理本轮资源；失败和阻塞保留复现数据，持续任务先取消。审计及平台管理的会话空间允许留存。清理异常另记问题，详见 cleanup.json 和各节点 data.json。",
              "", "已提交 bug 关联保留真实断言，不使用 xfail 或跳过。通过后待确认回归，不自动更改工单。认证状态只保存在内存。"]
    _write(state, "report.md", "\n".join(lines))
