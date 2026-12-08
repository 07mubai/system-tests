# 消息 APP 本轮自动化验收记录

日期：2026-11-19。环境：https://os-beta.zleap.com/；阶段：pre_release。

已在 `C:\python\pytest-auto-sys` 编写并使用 pytest + Python Playwright、可见 Chromium 运行消息 APP 测试。UI 操作结合真实 API 核验业务数据，使用两名普通专用测试成员。未执行正式环境，验证码登录不在范围内。

**当前发布门禁为失败。** 54 个功能组共收集 60 个参数化项，其中含 5 个外部群阻塞占位；这不表示完整覆盖 54 组的所有业务分支。覆盖边界见 [覆盖说明](message-automation-coverage.md)。

## 实跑结果与复测关系

|运行目录（runs/）|执行范围|通过|未通过|阻塞|说明|
|---|---|---:|---:|---:|---|
|MESSAGE-final-20261119|全量 60 项|35|17|8|按用例聚合 setup/call/teardown，清理失败优先于业务断言通过|
|MESSAGE-targeted-recheck-20261119|003、004、007、031、036、039、054|3|4|0|003/004/031 修正定位器后通过；039/054 由下一轮结论取代|
|MESSAGE-preview-recheck-20261119|039、054|0|1|1|039 后端真实禁发失败；054 Canvas 正文核验受限|

全量 pytest 原始终端统计为 **43 passed、9 failed、8 skipped、8 teardown errors**，约 20 分 50 秒。8 个 teardown errors 发生在业务断言通过的项上，因此合并为 35 passed、17 failed、8 blocked；不能将 8 个清理错误当成额外的第 61–68 个用例。BLOCKED 在 pytest 中以 skip 实现，报告单独分类。

三次运行保留独立结果，不累计为一个新的全量通过率。旧脚本的失败证据仍保留，最新结论以下表为准。

- [全量原始报告](../runs/MESSAGE-final-20261119/report.html)、[全量判定数据](../runs/MESSAGE-final-20261119/results.json)
- [7 项定向复测](../runs/MESSAGE-targeted-recheck-20261119/report.html)
- [最后 2 项复测](../runs/MESSAGE-preview-recheck-20261119/report.html)、[判定数据](../runs/MESSAGE-preview-recheck-20261119/results.json)

## 待处理的业务行为

|功能组|实际观察与预期差异|最新判定/复现位置|
|---|---|---|
|MESSAGE-007 草稿持久化|通过真实键盘输入并确认编辑器已有文字，切换会话再返回后草稿为空。|复测仍失败，见 targeted-recheck 对应用例目录。|
|MESSAGE-036 文件夹引用草稿|插入文件夹引用并输入草稿后刷新，文字草稿仍在，文件夹引用丢失。|复测仍失败，见 targeted-recheck 对应用例目录。|
|MESSAGE-013 / 017 实时同步与编辑|编辑后发送者保存成功，对端会话摘要更新，但已打开的消息气泡仍显示旧文，15 秒内未出现新内容。|全量失败，保留双端 UI、截图与真实消息数据供排查。|
|MESSAGE-039 删除 Agent 后禁发|前端编辑器 `contenteditable=false` 正常；专用 Agent 删除后，后端 `POST /conversations/2199/messages` 仍返回 HTTP 200 / code 0。后续 GET 读到活动消息 573699。|最后复测失败；这是后端与既定禁发契约不一致，未声称前端仍可输入。|

MESSAGE-039 的专用 Agent 为 1902（已删除），保留会话 2199、测试根目录 14233 和实际消息 573699。[落库核验](../runs/MESSAGE-preview-recheck-20261119/deleted-agent-persistence.json)。

MESSAGE-003 好友生命周期、MESSAGE-004 关注/已安装应用列表、MESSAGE-031 解散群组的初次失败属于定位器/浮层处理问题，修正后定向复测通过，不列为产品 bug。MESSAGE-039 早期“输入框还存在/可编辑”的判定已被属性检查取代。

## 新增链路：读取非空文件夹并生成 HTML

代码：`tests/message/test_agent.py::test_agent_reads_nonempty_folder_saves_and_reopens_html_report`，编号 MESSAGE-054。

1. 在唯一测试目录上传 `项目说明.md`、`验收明细.txt`，包含批次标记、负责人和项目数量；生成提示词不直接提供这些事实。
2. 在消息 APP 新建专用 Agent 对话，引用此非空文件夹，要求实际读文件并在同目录保存 HTML 报告。
3. 下载真实产物，核验 HTML 格式、源文件名、批次标记、负责人、项目明细数字以及汇总数字 50/43/7。
4. 从文件夹通过 Wordcraft 打开，关闭后重开；核验 iframe/Canvas 已加载，保存文件内容未变化，保存两次预览截图。
5. Canvas 正文未暴露可访问文本，不能完成自动化正文比对，最终记 **BLOCKED，待人工核验**。不能只凭打开应用判通过，也不能将旧文本定位器失败认定为“没有渲染”。

本轮保留目录 `QAM054f92b07d2e`（空间 14236）、Agent 1903、会话 2200、会话空间 14238 及实际产物。最终重开截图可见报告标题、批次标记 `RELEASE-QAM054f92b07d2e` 和两页文档。

- [实际 HTML 产物](../runs/MESSAGE-preview-recheck-20261119/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/generated-report.html)
- [首次打开截图](../runs/MESSAGE-preview-recheck-20261119/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/wordcraft-html-open-1.png)
- [关闭后重开截图](../runs/MESSAGE-preview-recheck-20261119/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/wordcraft-html-open-2.png)

## 阻塞与尚未实现的分支

- MESSAGE-040：CAD/DXF、Wordcraft/DOCX、Deckcraft/PPTX 三项已准备有效非空样例，Agent 打开应用、实际 iframe/Canvas 及文件夹重开已有证据，下载文件字节不变；正文自动核验受限，三项 BLOCKED。Agent 自行创作办公文件的分支尚未实现。
- MESSAGE-049–053：缺少明确授权的专用外部测试群及对应平台接入。五项仅为 BLOCKED 占位，未执行外部群双向发送。
- MESSAGE-054：最后复测增加 Canvas 正文人工核验边界，详见上节。
- 通讯录跨企业/游客、全权限矩阵、所有分页/长度边界、麦克风和 ASR 准确率等未覆盖分支见覆盖说明，不计本轮通过。

## 数据清理与留存

成功项按资源账本清理；失败/阻塞项保留复现业务对象、脱敏截图及响应证据。审计允许留存。应用安装作为专用账号前置配置保留。

全量中 8 项业务断言通过但清理未满足要求：005、033、034、035、037、038、043、045。当前后端按生命周期保留单聊会话空间和历史，并禁止直接删除此类空间，因此记录清理错误并让门禁失败，不自动认定为产品 bug。

|功能组|会话 ID|保留系统空间 ID|
|---|---|---|
|034|2133|14090|
|037|2135|14096|
|038|2136|14099|
|043|2138|14105|
|035|2140|14111|
|005|2141|14117|
|045|2188|14209|
|033|2191|14215|

MESSAGE-045 的会议记录 19 已结束；当前测试契约无支持的会议删除接口，记录留存。探索准备创建的动态 25、任务清单 base 27、便签 1、群 2031/空间 13850、Agent 1861/空间 13851 已清理并核验不可读；探索会议 17 已结束，会话历史空间 13852 受同一保留规则限制。[探索清理记录](../runs/message-discovery/cleanup-final.json)。

最后对历史消息运行账本扫描活动 Agent turn、任务和会议，只处理登记的本轮资源。扫描时没有发现需要再停止的活动。两个早期 @提醒用例账本 JSON 损坏，未修改原证据；已按其中明确登记的会话 2094–2097 补充只读检查，均无活动 turn/任务。[活动扫描记录](../runs/MESSAGE-preview-recheck-20261119/owned-activity-stop.json)、[旧账本补充核验](../runs/MESSAGE-preview-recheck-20261119/legacy-ledger-activity-check.json)。本次创建的浏览器已关闭。

## 执行命令

在 VS Code PowerShell 中：

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --headed
```

仅执行新增 HTML 链路：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --headed --case-id MESSAGE-054
```

多项可重复 `--case-id`，每轮使用新的运行目录。正式环境需用户明确选择本轮目标后再执行。
