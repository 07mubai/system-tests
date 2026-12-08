"""Build an auditable latest-node view without changing any raw run results."""
import json
from collections import Counter, defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RUNS=['MESSAGE-FULL-RELEASE-20261125','MESSAGE-RELEASE-UI-RECHECK-20261125','MESSAGE-RELEASE-UI-RECHECK2-20261125','MESSAGE-RELEASE-UI-RECHECK3-20261125','MESSAGE-RELEASE-AGENT-RECHECK4-20261125']
OUT=ROOT/'runs/MESSAGE-RELEASE-CONSOLIDATED-20261125';OUT.mkdir(exist_ok=True)
latest={};batches=[];baseline=None
for run in RUNS:
    data=json.loads((ROOT/'runs'/run/'results.json').read_text(encoding='utf-8'))
    cleanup=json.loads((ROOT/'runs'/run/'cleanup.json').read_text(encoding='utf-8'))
    nodes={r['nodeid'] for r in data['results']}
    assert len(nodes)==len(data['results']),run
    if baseline is None:baseline=nodes
    else:assert nodes<=baseline,run
    batches.append({'run':run,'counts':data['counts'],'release_gate':data['release_gate'],
                    'cleanup_status_counts':dict(Counter(x.get('status') for x in cleanup)),
                    'cleanup_issues':data.get('cleanup_issues',[])})
    for r in data['results']:
        latest[r['nodeid']]={**r,'source_run':run,
           'source_results':f'runs/{run}/results.json',
           'source_evidence_directory':f'runs/{run}/{r["evidence_directory"]}',
           'source_evidence_files':[f'runs/{run}/{f}' for f in r.get('evidence_files',[])]}
assert set(latest)==baseline
counts=Counter(r['status'] for r in latest.values())
assert counts=={'passed':80,'failed':4,'blocked':8},counts
groups=defaultdict(list)
for r in latest.values():groups[r['case_id']].append(r)
requirements=[]
for cid,nodes in sorted(groups.items()):
    status=next(s for s in ['failed','blocked','not_executed','skipped','passed'] if any(r['status']==s for r in nodes))
    requirements.append({'case_id':cid,'status':status,'executions':len(nodes),'scope':'named_assertions_only'})
result={'view_type':'latest_result_per_node_across_multiple_runs','date':'2026-11-25',
        'environment':'https://os-beta.zleap.com/','stage':'pre_release',
        'merge_rule':'Chronological run order; last actual pytest result wins for the same nodeid. Diagnostic observations do not override pytest statuses.',
        'source_runs':RUNS,'baseline_nodes':92,'counts':dict(counts),'release_gate':'failed',
        'requirements':requirements,'requirement_counts':dict(Counter(r['status'] for r in requirements)),
        'batches':batches,'results':list(latest.values()),
        'coverage_note':'Passing covers implemented named assertions only; see docs/message-automation-coverage.md.'}
(OUT/'latest-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
node054=next(r for r in latest.values() if r['case_id']=='MESSAGE-054')
diag=Path(node054['source_evidence_directory'])/'preview-diagnostic'
full=ROOT/'runs'/RUNS[0]/'results.json'
full_data=json.loads(full.read_text(encoding='utf-8'))
lines=['# 消息 App 新版测试环境全量回归：2026-11-25','',
'环境：`https://os-beta.zleap.com/`；阶段：`pre_release`；Python pytest + Playwright Chromium。当前记录仅涵盖消息 App 已实现的自动化范围。','',
'## 执行结果','',
'全量原始批次 `MESSAGE-FULL-RELEASE-20261125`：**92 节点，78 通过、9 失败、5 阻塞，0 未执行**。54 个功能组为 42 通过、7 失败、5 阻塞。发布门禁失败。','',
f'适配新版页面入口并定向补测后，同一节点取最后一次实跑结果：**92 节点，80 通过、4 失败、8 阻塞**；54 个功能组为 {result["requirement_counts"].get("passed",0)} 通过、{result["requirement_counts"].get("failed",0)} 失败、{result["requirement_counts"].get("blocked",0)} 阻塞。发布门禁仍失败。**这是跨批次合并视图，不是一次新的全量执行**。所有原始报告及断言结果保留。','',
'| 批次 | 通过 | 失败 | 阻塞 | 说明 |','| --- | ---: | ---: | ---: | --- |']
notes=['完整执行全部 92 节点','第一轮新版 UI 适配补测','第二轮适配；技能装配通过','超级 Agent 能力通过；办公 Canvas 内容验收阻塞','实际读取文件通过；引用和 HTML 链路仍失败']
for batch,note in zip(batches,notes):
    c=batch['counts'];run=batch['run'];lines.append(f'| [{run}](../runs/{run}/report.html) | {c["passed"]} | {c["failed"]} | {c["blocked"]} | {note} |')
lines+=['',f'[最新节点合并 JSON](../runs/{OUT.name}/latest-results.json) · [原始全量报告](../runs/{RUNS[0]}/report.html) · [原始全量结果](../runs/{RUNS[0]}/results.json)','',
'## 既有缺陷的回归结论','',
'| 用例 / 任务 | 本轮结果 | 结论和范围 |','| --- | --- | --- |',
'| MESSAGE-033 / 任务54 | 通过 | 历史失败的 `specific-all-two-agents` 本轮通过；18 个矩阵组合及额外提及回复分支共19节点通过。仅说明本轮未复现，未修改或关闭工单。 |',
'| MESSAGE-013、017 / 任务51 | 失败 | 发送方编辑普通成员聊天消息后，接收方15秒内未实时显示新正文。历史工单所述“切换会话后刷新”作为既有复现说明保留；本轮失败断言为接收方当前会话正文未更新。 |',
'| MESSAGE-036 / 任务50 | 失败 | 新版入口已成功插入文件夹引用；刷新后草稿里的移除引用按钮消失，引用未保留。 |',
'| MESSAGE-054 / 任务53 | 失败 | 补查原消息，报告文件名呈普通段落文本，30秒内未出现匹配链接或预览按钮；未进入样式/交互验收。与历史不可点击预览现象一致；本轮没有定位内部根因。 |',
'| MESSAGE-054 / 任务55 | 本轮未观察到50319 | 本轮 HTML 真实存在，但未保存到指定源文件夹；消息中无可点击入口。不能据此认定历史50319已彻底修复，也不能计完整链路通过。 |','',
'## 四个失败节点','',
'| 用例 | 当前失败点 | 最近实跑批次 |','| --- | --- | --- |']
reasons={'MESSAGE-013':'接收方编辑正文未实时同步','MESSAGE-017':'编辑保存后接收方正文未实时同步','MESSAGE-036':'刷新后文件夹引用丢失','MESSAGE-054':'420秒内未在指定源文件夹找到报告；补查消息也无可点击预览入口'}
for r in latest.values():
    if r['status']=='failed':lines.append(f'| {r["case_id"]} | {reasons[r["case_id"]]} | [{r["source_run"]}](../{r["source_evidence_directory"]}/data.json) |')
lines+=['','## HTML 报告的独立核验','',
'测试源文件夹 `QAM05488a428f13`（16101）包含两份非空文件：项目说明.md（3847）与验收明细.txt（3848）。Agent 回复中的项目、数量、负责人和批次标记与真实源文件一致。MESSAGE-037 的独立标记读取用例也已通过。','',
'报告 `QAM05488a428f13-report.html`（3851）经接口实际读取成功：MIME 为 text/html，25,314 字节，位于当前会话空间16103；该空间另有同名产物3849。指定源文件夹16101仍只有两个源文件。源码存在批次标记、CSS、JavaScript、筛选和主题控件；源码检查不等于浏览器交互通过。','',
'原会话2817显示文件名，但没有可点击报告链接/按钮，样式、筛选、排序、主题和明细交互均未执行到。Agent 声称源文件夹只读，此为其回复，尚未独立验证权限原因。前台能力按用户确认的产品设定使用超级 Agent；此文件读取/生成用例使用可处理文件的独立 Agent，其失败未归因为自建 Agent 前台能力差异。','',
f'[补查接口证据](../{diag.as_posix()}/final-result.json) · [消息页面截图](../{diag.as_posix()}/chat-preview-final.png) · [回读的 HTML 源码](../{diag.as_posix()}/report-source.html)','',
'## 八个阻塞节点','',
'| 范围 | 节点数 | 已执行部分 | 阻塞原因 |','| --- | ---: | --- | --- |',
'| MESSAGE-040：CAD、Word、PPT | 3 | 超级 Agent 在简易模式打开真实文件，关闭后经文件夹重新打开，源文件字节一致 | Canvas 已加载，但无可访问的正文核验接口；当前脚本保守保留 blocked，需截图人工验收或增加内容观测能力。 |',
'| MESSAGE-049～053：外部平台群链路 | 5 | 前置条件检查 | 缺少获授权的专用飞书/钉钉/企微群及绑定资源。 |','',
'截图观察：CAD 图形和样例标记可见；Word 中文正文和样例标记可见；PPT 英文标记与数字可见，中文显示方框。PPT 同时出现字体缺失提示，尚未确认原因，不以此替代内容断言。','']
for r in latest.values():
    if r['case_id']=='MESSAGE-040' and 'office_file_and_reopens' in r['nodeid']:
        key=next(k for k in ('cadcraft','wordcraft','deckcraft') if k in r['nodeid'])
        lines.append(f'- [{key} 重新打开截图](../{r["source_evidence_directory"]}/{key}-file-reopen.png)')
lines+=['','## 已通过的重点链路','',
'通讯录游客/超管视野、跨企业及游客好友分支、双方“我的朋友”、应用分享卡片、资料卡单聊、同账号多端已读、角色实时事件、AI候选与过滤、多级回复、撤回、250条历史滚动、多Agent回复矩阵、新群主增删成员及授权/撤销均在本轮相应断言中通过。超级 Agent 打开 CAD 能力、超级 Agent 安排自建助手执行并核验独立子回合通过。技能装配用例包含接口装配和持久化核验，不能代表未实现的所有 UI 装配分支均覆盖。','',
'## 清理与复现数据','',
'通过的测试资源按原策略删除并清空回收站；失败/阻塞的用例资源保留回归。以下为清理台账的资源记录数，含登录会话，不能当作用例数量相加。','',
'| 批次 | 删除并清空 | 登录会话撤销并核验 | 留存回归 | 清理异常 |','| --- | ---: | ---: | ---: | ---: |']
for b in batches:
    c=b['cleanup_status_counts'];lines.append(f'| [{b["run"]}](../runs/{b["run"]}/cleanup.json) | {c.get("deleted_and_purged",0)} | {c.get("revoked_and_verified",0)} | {c.get("retained_for_regression",0)} | {len(b["cleanup_issues"])} |')
lines+=['','独立补查未新增业务数据，仅读取保留会话及文件，所建登录会话已撤销。用户超级 Agent 原历史、审计、平台管理会话空间、已结束会议历史按约定留存。本轮未新增或关闭工单。','',
'## 脚本调整和校验','',
'适配“文件、任务 / 技能”和新的文件引用选择器；引用控件限定聊天正文，避免同名控件干扰。超级 Agent 新话题准备等待历史加载，并处理已有空话题状态。HTML 目标保存超时会采集真实回复及任务状态，仍保持失败断言。','',
'实跑验证见各批次；补充执行 Python 编译及消息报告规则校验9项通过。最后追加的超时证据采集只做编译检查，未再触发完整Agent生成回合。','',
'## 全部功能组最新结果','',
'这里只统计已实现节点；更细分的覆盖缺口仍见 [覆盖范围](message-automation-coverage.md)。','',
'| 功能组 | 最新状态 | 节点数 | 最近结果来源 |','| --- | --- | ---: | --- |']
cn={'passed':'通过','failed':'失败','blocked':'阻塞'}
for g in requirements:
    sources=sorted({r['source_run'] for r in groups[g['case_id']]},key=RUNS.index)
    links='、'.join(f'[{s}](../runs/{s}/report.html)' for s in sources)
    lines.append(f'| {g["case_id"]} | {cn[g["status"]]} | {g["executions"]} | {links} |')
(ROOT/'docs/message-release-retest-20261125.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
# Keep all existing historical evidence while making the newest result prominent.
p=ROOT/'docs/message-latest-acceptance.md';text=p.read_text(encoding='utf-8')
marker='## 新版测试环境回归（当前最新）'
assert marker not in text
insert='''## 新版测试环境回归（当前最新）

2026-11-25 原始全量 `MESSAGE-FULL-RELEASE-20261125`：**92 节点，78通过、9失败、5阻塞，0未执行**。新版UI适配及定向补测后，按节点最后一次实跑合并为 **80通过、4失败、8阻塞**，发布门禁失败。合并结果来自多个批次，未改写原始全量统计。

失败：MESSAGE-013/017 接收方编辑正文未实时同步；MESSAGE-036 刷新后引用丢失；MESSAGE-054 报告保存到会话空间而非指定源文件夹，消息中无可点击预览入口。MESSAGE-033 历史失败组合本轮通过，19个相关节点全部通过。既有工单未自动关闭。本轮未观察到50319。

阻塞：3个办公文件Canvas正文自动核验节点；5个外部平台授权资源节点。CAD/Word截图内容可见，PPT中文显示方框，详细观察保留在报告中。

[本轮完整回归记录](message-release-retest-20261125.md) · [最新节点合并JSON](../runs/MESSAGE-RELEASE-CONSOLIDATED-20261125/latest-results.json) · [原始全量HTML报告](../runs/MESSAGE-FULL-RELEASE-20261125/report.html)

以下为此前批次记录，保留历史统计；当前状态以上述新版回归为准。

'''
anchor='## 产品设定修正后的当前状态'
assert anchor in text
text=text.replace(anchor,insert+'## 历史：产品设定修正后的定向状态',1)
text=text.replace('## 2026-11-25 五项补充验证（最新定向结果）','## 历史：2026-11-25 五项补充验证',1)
text=text.replace('## 2026-11-25 最近一次全量（补充验证前）','## 历史：2026-11-25 早前全量（补充验证前）',1)
p.write_text(text,encoding='utf-8')
p=ROOT/'docs/message-unified-execution.md';text=p.read_text(encoding='utf-8')
start=text.index('2026-11-25 批次 `MESSAGE-FULL-20261125`',text.index('## 最近一次全量'))
end=text.index('\n\n',start)
text=text[:start]+'''2026-11-25 新版环境全量批次 `MESSAGE-FULL-RELEASE-20261125`：**92节点，78通过、9失败、5阻塞，0未执行**。适配新版入口并定向补测后，同节点最后一次实际结果合并为 **80通过、4失败、8阻塞**；此为跨批次视图，发布门禁失败。MESSAGE-033历史失败组合本轮通过；编辑正文实时同步、引用草稿刷新及HTML报告链路仍失败。3个办公Canvas正文核验和5个外部平台资源节点阻塞。通过资源清理，失败/阻塞资源保留，清理无异常。见[新版回归记录](message-release-retest-20261125.md)、[最新验收](message-latest-acceptance.md)、[原始全量HTML报告](../runs/MESSAGE-FULL-RELEASE-20261125/report.html)及[合并结果JSON](../runs/MESSAGE-RELEASE-CONSOLIDATED-20261125/latest-results.json)。

此前同日全量 `MESSAGE-FULL-20261125`：90节点、73通过、11失败、6阻塞，保留其历史结果；[早前问题台账](message-full-findings-20261125.md)。'''+text[end:]
p.write_text(text,encoding='utf-8')
print(json.dumps({'nodes':len(latest),'counts':dict(counts),'groups':result['requirement_counts'],'report':'docs/message-release-retest-20261125.md'},ensure_ascii=False))
