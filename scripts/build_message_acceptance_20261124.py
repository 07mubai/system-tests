"""Reconcile Nov 23 full-suite results with Nov 24 scoped reruns."""
from __future__ import annotations
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "MESSAGE-EXPANDED-RECONCILED-20261123"
RERUNS = ("MESSAGE-ADJUSTED-20261124", "MESSAGE-GUEST-RECOVERY-20261124")
OUTPUT = "MESSAGE-ADJUSTED-RECONCILED-20261124"
RANK = {"passed": 0, "skipped": 1, "blocked": 2, "failed": 3}

def read(run, filename="results.json"):
    return json.loads((ROOT / "runs" / run / filename).read_text(encoding="utf-8"))

def build():
    baseline = read(BASE)
    removed = [r["nodeid"] for r in baseline["results"]
               if "test_historical_server_time_boundaries" in r["nodeid"]]
    assert len(removed) == 6, "Expected exactly six withdrawn time conditions"
    merged = {r["nodeid"]: r for r in baseline["results"] if r["nodeid"] not in removed}
    sources = list(baseline["sources"])
    for run in RERUNS:
        result = read(run)
        assert result["run_complete"], f"Incomplete source: {run}"
        assert result["stage"] == "pre_release"
        assert result["environment"].rstrip("/") == "https://os-beta.zleap.com"
        partial = read(run, "results.partial.json")
        # Final reports mask the literal admin role because it matches a configured username.
        for phase in partial:
            phase["nodeid"] = phase["nodeid"].replace("test_directory_role_visibility[chromium-admin]", "test_directory_role_visibility[chromium-[REDACTED]]")
        for row in result["results"]:
            phases = [p for p in partial if p["nodeid"] == row["nodeid"]]
            assert phases and row["status"] == max(phases, key=lambda p: RANK[p["status"]])["status"]
            assert row["nodeid"] in merged, f"Unexpected node: {row['nodeid']}"
            merged[row["nodeid"]] = dict(row, source_run=run,
                phase_results=[{k: p[k] for k in ("phase", "status", "duration_seconds")} for p in phases])
        sources.append({"run": run, "counts": result["counts"], "run_complete": True,
                        "reported_executions": result["reported_executions"]})
    rows = sorted(merged.values(), key=lambda r: (r["case_id"], r["nodeid"]))
    counts = dict(Counter(r["status"] for r in rows))
    assert len(rows) == 90
    categories = Counter("cleanup" if r["phase"] == "teardown" else "business"
                         for r in rows if r["status"] == "failed")
    output = ROOT / "runs" / OUTPUT
    output.mkdir(exist_ok=True)
    payload = {"aggregation": "latest_result_per_node",
        "aggregation_note": "Nov 23 full-suite baseline plus Nov 24 scoped reruns; not a Nov 24 full-suite execution. Worst phase status is retained.",
        "date": "2026-11-24", "module": "message", "environment": "https://os-beta.zleap.com/",
        "stage": "pre_release", "sources": sources, "baseline": BASE,
        "withdrawn_nodes": removed, "counts": counts, "failure_counts": dict(categories),
        "reported_executions": len(rows), "release_gate": "failed", "results": rows}
    (output / "results.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# 消息模块最新结果逐项汇总", "", "日期：2026-11-24；环境：https://os-beta.zleap.com/；阶段：pre_release。", "",
        "本报告沿用 2026-11-23 全量及定向补跑结果，再合并 2026-11-24 的两批定向补跑；不是 11 月 24 日重新全量执行。同一节点使用最新运行结果，每次运行保留 setup/call/teardown 中最严重结果。", "",
        "按用户确认移除 MESSAGE-017、018 六个重复历史时间占位项；现有发送后编辑、撤回继续保留。", "",
        "|来源|通过|失败|阻塞|", "|---|---:|---:|---:|"]
    for source in sources:
        n, c = source["run"], source["counts"]
        lines.append(f"|[{n}](../{n}/results.json)|{c.get('passed',0)}|{c.get('failed',0)}|{c.get('blocked',0)}|")
    lines.extend(["", f"最新 {len(rows)} 项：{counts.get('passed',0)} 通过、{counts.get('failed',0)} 失败、{counts.get('blocked',0)} 阻塞；发布门禁失败。失败包含 {categories['business']} 项业务断言和 {categories['cleanup']} 项清理失败。", "",
        "MESSAGE-039 与 MESSAGE-003 游客单聊的 call 均通过，但 teardown 失败，整体计失败。游客 MESSAGE-002 首次服务响应异常已被后续补跑通过替换，历史证据保留。", "",
        "|功能编号|最新状态|阶段|节点|证据来源|", "|---|---|---|---|---|"])
    for r in rows:
        source = r["source_run"]
        lines.append(f"|{r['case_id']}|{r['status']}|{r['phase']}|`{r['nodeid']}`|[{source}](../{source}/results.json)|")
    lines.extend(["", "## 缺陷提交", "", "MESSAGE-036 已登记 beta.zexrtq.com 的 zleap-os v1.0（清单 1）→ 消息（分组 13），任务 ID 50；附件 ID 62、63。目标表没有待开发选项，进度字段为空，未擅自设置开发中。详见 ../../task-sync/20261124-MESSAGE-036/verified-task.json。", "",
        "成功资源按测试账本清理，失败/阻塞复现数据保留。系统会话空间残留独立影响门禁，未自动认定为产品缺陷。"])
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "counts": counts, "failure_counts": dict(categories)}, ensure_ascii=False))

if __name__ == "__main__":
    build()
