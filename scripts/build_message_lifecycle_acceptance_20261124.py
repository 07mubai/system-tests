"""Reassess the confirmed space lifecycle rule, then merge actual scoped reruns.
Raw run receipts are immutable; this is an acceptance view, not a full rerun.
"""
import ast
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "MESSAGE-ADJUSTED-RECONCILED-20261124"
RERUN = "MESSAGE-LIFECYCLE-20261124"
OUTPUT = "MESSAGE-LIFECYCLE-RECONCILED-20261124"

def read(run, name="results.json"):
    return json.loads((ROOT / "runs" / run / name).read_text(encoding="utf-8"))

def build():
    baseline = read(BASE)
    merged = {r["nodeid"]: deepcopy(r) for r in baseline["results"]}
    reassessed = []
    for row in merged.values():
        if row["status"] != "failed" or row["phase"] != "teardown":
            continue
        marker = "E   AssertionError: [CLEANUP] "
        if marker not in row.get("reason", ""):
            continue
        issues = ast.literal_eval(row["reason"].split(marker, 1)[1].splitlines()[0])
        remaining = [i for i in issues if not (
            i.startswith("system session space ") and
            i.endswith("; lifecycle cleanup unavailable"))]
        if len(remaining) == len(issues):
            continue
        phases = [p for p in read(row["source_run"], "results.partial.json")
                  if p["nodeid"] == row["nodeid"]]
        assert any(p["phase"] == "call" and p["status"] == "passed" for p in phases)
        assert not any(p["phase"] != "teardown" and p["status"] in ("failed", "blocked") for p in phases)
        row["original_result"] = {k: row[k] for k in ("status", "phase", "reason")}
        row["acceptance_reassessment"] = {
            "rule": "User confirmed conversation and Agent spaces have no supported deletion; existence is not a cleanup failure",
            "excluded_issues": [i for i in issues if i not in remaining],
            "remaining_issues": remaining,
            "rerun": False,
        }
        if remaining:
            row["reason"] = "[CLEANUP] " + str(remaining)
        else:
            row.update(status="passed", phase="call", reason=None)
        reassessed.append({"nodeid": row["nodeid"], "status": row["status"],
                           "remaining_issues": remaining})
    assert len(reassessed) == 10
    rerun = read(RERUN)
    assert rerun["run_complete"] and rerun["stage"] == "pre_release"
    assert rerun["environment"].rstrip("/") == "https://os-beta.zleap.com"
    for row in rerun["results"]:
        assert row["nodeid"] in merged
        merged[row["nodeid"]] = dict(row, source_run=RERUN)
    rows = sorted(merged.values(), key=lambda r: (r["case_id"], r["nodeid"]))
    counts = dict(Counter(r["status"] for r in rows))
    categories = dict(Counter("cleanup" if r["phase"] == "teardown" else "business"
                              for r in rows if r["status"] == "failed"))
    assert len(rows) == 90
    sources = list(baseline["sources"]) + [{"run": RERUN, "counts": rerun["counts"],
        "run_complete": True, "reported_executions": rerun["reported_executions"]}]
    payload = {"aggregation": "latest_result_per_node_with_explicit_policy_reassessment",
        "aggregation_note": "Historical full-suite baseline plus scoped reruns; space lifecycle acceptance reassessment is not a new test execution.",
        "date": "2026-11-24", "module": "message", "stage": "pre_release",
        "environment": "https://os-beta.zleap.com/", "baseline": BASE,
        "sources": sources, "acceptance_reassessments": reassessed,
        "counts": counts, "failure_counts": categories, "reported_executions": len(rows),
        "release_gate": "failed" if counts.get("failed") or counts.get("blocked") else "passed",
        "results": rows}
    output = ROOT / "runs" / OUTPUT
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# 消息模块空间生命周期规则修正后的验收汇总", "",
        "日期：2026-11-24；测试环境：https://os-beta.zleap.com/。", "",
        "本报告为历史全量结果、定向补跑与用户确认规则的重新判定合并；不是重新执行全量。原始运行结果和清理日志保留。", "",
        "系统管理的群聊空间、单聊后台空间与 Agent 空间无用户删除能力；其仍存在不属于清理失败。历史 10 个节点移除该错误判断，其中 9 个没有其他清理错误，1 个仍有会议历史清理限制。MESSAGE-039 已由本次实际补跑通过覆盖。", "",
        f"当前 {len(rows)} 项：{counts.get('passed', 0)} 通过、{counts.get('failed', 0)} 失败、{counts.get('blocked', 0)} 阻塞；失败包含 {categories.get('business', 0)} 项业务断言和 {categories.get('cleanup', 0)} 项清理问题。发布门禁未通过。", "",
        f"本次真实补跑 {rerun['reported_executions']} 项：{rerun['counts']}；该批次清理无错误。", "",
        "MESSAGE-017 发送方编辑后正文约 94ms 更新，HTTP 保存成功且 edited_flag=1；接收方已先看到原消息，但 15 秒内正文仍旧，侧栏摘要已更新。群聊 2361、消息 574477，复现数据保留。MESSAGE-013 同类实时编辑断言失败；MESSAGE-018、039 和角色实时事件通过。", "",
        "|功能编号|状态|阶段|判定依据|证据来源|", "|---|---|---|---|---|"]
    for row in rows:
        basis = "历史执行通过；按确认的空间规则重新判定" if row.get("acceptance_reassessment") else "实际运行结果"
        if row.get("acceptance_reassessment", {}).get("remaining_issues"):
            basis = "空间判定撤销；会议历史清理问题保留"
        source = row['source_run']
        lines.append(f"|{row['case_id']}|{row['status']}|{row['phase']}|{basis}|[{source}](../{source}/results.json)|")
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "counts": counts, "failure_counts": categories}, ensure_ascii=False))

if __name__ == "__main__":
    build()
