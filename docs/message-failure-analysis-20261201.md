# 消息 App 回归结果与脚本修正（2026-12-01）

环境：`https://os-beta.zleap.com/`；阶段：`pre_release`；Python pytest + Playwright Chromium。沿用已确认的消息测试范围，外部平台群聊 MESSAGE-049～053 排除。

## 实际执行

|批次|执行范围|通过|失败|阻塞|未执行|耗时|
|---|---|---:|---:|---:|---:|---|
|[MESSAGE-20261201-141555](../runs/MESSAGE-20261201-141555/report.html)|全量 87 节点|82|5|0|0|31分20秒|
|[MESSAGE-20261201-145715](../runs/MESSAGE-20261201-145715/report.html)|MESSAGE-038/040，6 节点|1|2|3|0|5分05秒|
|[MESSAGE-DISPATCH-20261201-150722](../runs/MESSAGE-DISPATCH-20261201-150722/report.html)|超级助手派发，1 节点|1|0|0|0|25秒|

按同一节点最后一次真实执行合并，87 节点为 **83 通过、1 失败、3 阻塞**；0 普通跳过、0 未执行，发布门禁失败。这是一次全量加两次定向复测的合并状态，不是脚本修正后再次全量。[合并 JSON](../runs/MESSAGE-CONSOLIDATED-20261201/latest-results.json)记录每个节点来源及证据目录。pytest 中的 3 个 skipped 均包含明确的 `[BLOCKED]` 原因，在统一结果中归为阻塞。

对比 2026-11-30 最新合并状态（55通过、32失败）：29 个节点由失败转为通过，3 个由失败转为阻塞，1 个由通过转为失败。原始结果均保留，不覆盖历史失败。

## 剩余失败与阻塞

|功能|状态|实际观察与验收边界|
|---|---|---|
|MESSAGE-038 对话技能装配|失败，1节点|读取 `GET /skills-hub/mine` 返回 HTTP 200、业务码 50000；全量及定向复测均复现。失败发生在获取可用技能阶段，尚未到达装配、新话题及移除验收，服务端根因待进一步定位。|
|MESSAGE-040 简易模式 CAD / Word / PPT|阻塞，3节点|定向复测已到达办公应用打开和文件重新打开；Canvas 未提供可访问的源文件名/正文自动核验接口。窗口打开不足以确认正文正确，保留截图供人工核验，未计通过。|

技能接口[失败证据](../runs/MESSAGE-20261201-145715/tests_message_test_agent.py__test_conversation_skill_assembly_persist_new_topic_remove_chromium_/data.json)。办公预览证据分别为 [CAD](../runs/MESSAGE-20261201-145715/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_/)、[Word](../runs/MESSAGE-20261201-145715/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_/)、[PPT](../runs/MESSAGE-20261201-145715/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_/)。

## 关键通过项

- **MESSAGE-054**：实际读取非空源文件夹后生成并保存有效 HTML，16,606 字节，production_id `4436`。按用户已确认的「生成并保存非空有效 HTML」验收通过；本轮不据此认定历史预览点击工单修复。[HTML 证据副本](../runs/MESSAGE-20261201-141555/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/generated-report.html)与[执行数据](../runs/MESSAGE-20261201-141555/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/data.json)已留存，成功资源清理不影响本地证据。
- **MESSAGE-033**：19 个多 Agent 回复策略节点全部通过，含历史缺陷对应组合。已有工单未自动关闭。
- **MESSAGE-013/017、MESSAGE-036**：实时正文同步、文件夹引用及草稿相关节点通过。
- **MESSAGE-040 CAD 对照**：在跳过新手引导后，直接打开及用户超级助手打开 CAD 的链路通过；不将此项等同于另三条 Canvas 正文验收通过。
- **MESSAGE-040 超级助手派发**：修正等待后，核验指定自建 Agent 独立完成、回复含本轮唯一标记和计算结果 933，定向复测通过。
- Agent 新话题、文件读取、待办、排队和会议等此前失败节点本轮通过。两批较大运行的 `data.json` 中未发现上一轮的 50319；不据此判断服务端根因或部署版本。

## 脚本调整及实际验证

|文件|变更|验证结果|
|---|---|---|
|`support/onboarding.py`|保留 driver tour 跳过处理，增加对文件夹「从一份文件开始，让资料流动起来」对话框的精确识别；点击明确的「跳过引导」并等待对话框消失。|原始全量的两条点击遮挡已在补测消失；CAD 对照通过，简易 PPT 到达正文核验。|
|`tests/message/test_capability_followup.py`|超级助手完成回复可能仅代表异步派发回执；在原有180秒期限内继续等待指定目标 Agent 完成，不再以超级助手完成就提前退出。保留独立完成记录、唯一标记及计算结果断言。|精确节点复测1通过，25.02秒。|

原始全量 CAD/Word 还观测到预览已打开但 Agent turn 在90秒后仍 active；定向复测未再次出现，原始超时记录保留，不宣称已查明产品原因或稳定修复。

## 清理与证据

三批运行均正常结束，无共享浏览器断开，`cleanup_issues` 均为空。以下为清理账本记录条数，不是独立资源总数：

|批次|删除并清空回收站|撤销并核验|失败/阻塞数据保留|
|---|---:|---:|---:|
|全量|82|12|5|
|6节点定向|1|4|5|
|派发定向|1|4|0|

成功测试资源按账本清理；失败及阻塞资源保留供回归。历史失败批次的数据仍留存，不因新批次通过而擅自清理。审计、会议历史及按约定不删除的系统/会话空间可保留。详见三批 [全量清理账本](../runs/MESSAGE-20261201-141555/cleanup.json)、[定向清理账本](../runs/MESSAGE-20261201-145715/cleanup.json)、[派发清理账本](../runs/MESSAGE-DISPATCH-20261201-150722/cleanup.json)。

本轮仅在测试环境执行，未提交新 Bug、未改工单状态，未改业务代码或部署。未核实线上部署版本，不能将本地仓库版本视为部署版本。
