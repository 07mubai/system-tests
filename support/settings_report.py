"""System Settings execution plan and per-requirement report."""
import json
from support.execution import execution_fields
from support.environment_scope import describe
from support.settings_scope import ACTIVE_CASES

DESCRIPTION = "系统设置模块：导航权限、系统配置、通知应用开关、免打扰、快捷键、默认应用、存储用量、壁纸。"

SETTINGS_REPORT = dict(
    module="settings", app_name="系统设置", active_cases=ACTIVE_CASES, description=DESCRIPTION,
    cleanup_note="每条用例执行后自行还原：系统配置开关回原值、通知应用开关回原值、免打扰回原值、"
                 "快捷键恢复默认、默认应用写回原应用、壁纸回原色板或恢复默认。",
    coverage_doc="docs/settings-automation-coverage.md",
)


def _aggregate(state, collect_only):
    rows = []
    for test in state["collected"]:
        phases = [r for r in state["results"] if r["nodeid"] == test["nodeid"]]
        terminal = next((r for status in ("failed", "blocked", "skipped", "passed")
                         for r in phases if r["status"] == status), None)
        if terminal:
            rows.append({**terminal,
                         "duration_seconds": round(sum(r["duration_seconds"] for r in phases), 3)})
        else:
            rows.append({**test, "status": "not_executed", "duration_seconds": 0,
                         "reason": "仅收集，未执行业务测试" if collect_only else "本测试节点未产生执行结果"})
    return rows


def write_plan(state, **options):
    options = options or SETTINGS_REPORT
    module, app_name, active_cases, description, cleanup_note = (
        options[k] for k in ("module", "app_name", "active_cases", "description", "cleanup_note"))
    settings = state["settings"]
    plan = {"module": module, "description": description,
            "environment": settings.base_url, "stage": settings.stage,
            **describe(settings), "not_applicable": state.get("environment_exclusions", []),
            "case_ids": list(active_cases),
            "executions": len(state["collected"]), "tests": state["collected"]}
    (state["run_dir"] / "test-plan.json").write_text(
        settings.redactor.clean(json.dumps(plan, ensure_ascii=False, indent=2)), encoding="utf-8")
    lines = [f"# {app_name}本轮执行清单", "", f"环境：{settings.base_url}",
             f"用例：{', '.join(active_cases)}。", "",
             cleanup_note,
             "前置条件不足标记为 blocked，不计通过。", "",
             "|用例|测试节点|账号前提|原因|", "|---|---|---|---|"]
    lines += [f"|{x['case_id']}|`{x['nodeid']}`|{x['prerequisite_status']}|"
              f"{x['prerequisite_reason'] or '—'}|" for x in state["collected"]]
    lines += ["", "## 环境不适用分支", ""]
    lines += [f"- {x['case_id']}：`{x['nodeid']}`；{x['reason']}"
              for x in plan["not_applicable"]] or ["无。"]
    (state["run_dir"] / "test-plan.md").write_text(
        settings.redactor.clean("\n".join(lines)), encoding="utf-8")


def write_report(session, exitstatus, state, **options):
    options = options or SETTINGS_REPORT
    module, app_name, active_cases, description, cleanup_note, coverage_doc = (
        options[k] for k in ("module", "app_name", "active_cases", "description", "cleanup_note", "coverage_doc"))
    directory, runtime, redactor = state["run_dir"], state["runtime"], state["settings"].redactor
    collect_only = session.config.getoption("collectonly", default=False)
    rows = _aggregate(state, collect_only)
    counts = {s: sum(r["status"] == s for r in rows)
              for s in ("passed", "failed", "blocked", "skipped", "not_executed")}

    requirements = []
    for case in active_cases:
        parts = [r for r in rows if r["case_id"] == case]
        status = next((s for s in ("failed", "blocked", "skipped", "passed")
                       if any(r["status"] == s for r in parts)), "not_executed")
        if status == "passed" and any(r["status"] == "not_executed" for r in parts):
            status = "not_executed"
        if not parts and any(x["case_id"] == case for x in state.get("environment_exclusions", [])):
            status = "not_applicable"
        requirements.append({"case_id": case, "status": status, "executions": len(parts)})

    gate = ("not_evaluated" if collect_only
            else "failed" if counts["failed"] or exitstatus not in (0, 5)
            else "blocked" if counts["blocked"] or counts["skipped"] or counts["not_executed"]
            or not rows else "passed")
    selected = bool(session.config.getoption("case_id"))
    fields = execution_fields(exitstatus, state.get("stop_reason"))
    if collect_only:
        fields.update(execution_status="collected_only", run_complete=False)

    summary = {**fields, "environment": state["settings"].base_url,
               "stage": state["settings"].stage, "module": module,
               "description": description, **describe(state["settings"]),
               "not_applicable": state.get("environment_exclusions", []),
               "counts": counts, "release_gate": gate,
               "gate_scope": "selected_cases" if selected else f"implemented_{module}_cases",
               "requirements": requirements, "active_case_ids": list(active_cases),
               "results": rows, "collected_executions": len(state["collected"]),
               "reported_executions": sum(r["status"] != "not_executed" for r in rows),
               "pytest_exit_code": exitstatus,
               "coverage_note": "A passed test confirms only its named assertions; "
                                f"see {coverage_doc}."}
    for filename, data in (("results.json", summary), ("events.json", runtime.events if runtime else []),
                           ("cleanup.json", runtime.cleanup if runtime else [])):
        (directory / filename).write_text(
            redactor.clean(json.dumps(data, ensure_ascii=False, indent=2)), encoding="utf-8")

    lines = [f"# {app_name}自动化执行报告", "", f"环境：{summary['environment']}",
             f"门禁：{gate}", f"执行状态：{summary['execution_status']}",
             f"停止原因：{summary['execution_stop_reason'] or '无'}",
             f"执行结果：{counts}", "",
             "失败保持 failed；前置条件不足标记为 blocked。通过只代表用例实际断言的分支，"
             f"完整范围与未自动化分支见 {coverage_doc}。", "",
             "|用例|结果|执行数|", "|---|---|---|"]
    lines += [f"|{r['case_id']}|{r['status']}|{r['executions']}|" for r in requirements]
    lines += ["", "## 环境不适用分支", ""]
    lines += [f"- {x['case_id']}：`{x['nodeid']}`；{x['reason']}"
              for x in summary["not_applicable"]] or ["无。"]
    for row in rows:
        if row["status"] != "passed":
            lines += ["", f"## {row['nodeid']}", "", row["status"], "", "```text", row["reason"], "```"]
    lines += ["", "## 数据及证据", "",
              cleanup_note,
              "失败截图自动脱敏并保存在本次运行目录；不生成认证 trace/HAR/video。"]
    (directory / "report.md").write_text(redactor.clean("\n".join(lines)), encoding="utf-8")
