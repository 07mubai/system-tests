# 消息 App 统一自动化执行流程

日期：2026-12-07

统一入口负责收集 tests/message 下全部功能文件和参数分支，当前增加简易模式展开引用回归；12-07基线为 49 个功能组、88 个测试节点。MESSAGE-049～053 已转为[手工验证](../manual/message-external-groups.md)，不再生成外部群阻塞占位。历史结果保留原始统计。保留按功能分文件的结构，避免单文件过大；不需要分别运行扩展、联动、Agent 策略等批次。

## 2026-12-07 入口调整

- AI 同事：消息 → AI 同事 → 新助手 → 自定义助手 → 形象选择 → 下一步 → 名字/工作定位 → 创建助手 → 发消息。公共 fixture 统一走这条入口，Agent 策略、技能装配和自建助手场景均复用。
- 自动化任务：消息 → 自动化。新增 MESSAGE-039 节点，验证计划创建、列表搜索、详情、编辑、禁用、刷新持久化、取消本次执行和删除；写操作后读取真实任务记录核验。
- 消息 → 任务仍为任务清单业务，保留 MESSAGE-042 现有创建、指派、评论、完成和持久化链路。
- 创建助手点击超时但后台已提交时，仅按本轮唯一随机名称查找并补记保留资源，不重复创建。周期任务无论用例通过或失败均先禁用计划、取消活动实例并读回确认；失败保留记录。
- 简易模式引用遮挡于2026-12-08定向复测通过：直接保持工作台展开插入引用，已移除收起/恢复绕行。新增MESSAGE-036的插入、移除、再次插入回归节点，见[修复回归](message-reference-fix-20261208.md)。

## 执行命令

在 VS Code 的 PowerShell 终端中：

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --headed
```

测试环境默认 https://os-beta.zleap.com/。账号从本地配置读取，每条用例使用专用资源。全量串行执行；Agent 分支可能等待数分钟。失败后继续后续测试；共享浏览器/驱动断开则停止并记录剩余未执行。

仅查看本轮清单，不登录、不产生业务数据：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --collect-only
```

按功能复测，可重复指定编号：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --headed --case-id MESSAGE-013 --case-id MESSAGE-017 --case-id MESSAGE-036
```

正式环境每轮须由用户指定后，再传入 `--stage post_release --target-url <本轮指定地址>`。运行目录自动唯一生成，也可使用新的 `--run-name`；禁止复用已有目录。

2026-11-26 用户所报 6 条失败的证据核对、缺陷关联及定向复测结果见 [排查记录](message-failure-analysis-20261126.md)。

## 结果和问题记录

每次执行写入 `runs/<本轮目录>/`：

|文件|用途|
|---|---|
|test-plan.md / test-plan.json|本轮全部测试节点、编号、已提交任务及证据目录|
|report.html / report.md|本轮统一报告、功能组及逐项结果|
|results.json|逐项最终结果，包含阶段结果、工单关联、证据路径及未执行节点|
|issues.partial.md / issues.partial.json|运行中每个已记录阶段后更新的问题与阻塞，异常中断仍可查看|
|issues.md / issues.json|最终问题、阻塞、跳过、未执行、清理异常台账，包含原因、阶段和后续动作|
|results.partial.json|运行中的原始阶段结果|
|cleanup.json / events.json|清理记录和运行事件|
|各测试节点目录/data.json、ui-*.txt、ui-*.png|实际资源、保留原因、脱敏页面证据；具体可用文件列在问题台账|

`failed` 表示真实断言或执行阶段失败；`blocked` 表示前置条件/验收方法不足或基础设施阻塞；`skipped` 单独记录，不算通过；`not_executed` 表示本轮未取得结果。setup 和 teardown 与业务 call 结果同时保留，避免清理错误遮盖原始失败。遇到阻塞时记录原因，不随意更改验收条件。

失败、清理异常或异常退出会使门禁失败；阻塞、跳过、未执行或覆盖缺口会阻止门禁通过。只收集清单时门禁为 not_evaluated，不能作为测试完成。通过仅代表测试实际断言覆盖的分支，完整范围及缺口见 message-automation-coverage.md。

## 已提交 bug 的处理

工单关联维护在 `support/message_known_bugs.py`，精确匹配测试函数或指定参数节点，不把同一功能组的其他分支一起标为有 bug：

|工单|功能/测试|已确认现象|当前登记|
|---|---|---|---|
|51|MESSAGE-013 实时编辑节点；MESSAGE-017 编辑取消/保存节点|接收方聊天正文编辑后未实时刷新，用户实测切换会话后恢复|开发中 / 邓祥柏|
|50|MESSAGE-036 文件夹引用草稿节点|刷新后文件夹引用丢失|开发中 / 邓祥柏|
|53|MESSAGE-054 读取文件夹并生成交互式 HTML 报告节点|消息中的 HTML 文件链接无法点击预览|开发中 / 邓祥柏|
|54|MESSAGE-033 specific-all-two-agents 参数节点|明确仅 @ 一名 Agent，两名 Agent 都被唤醒回复|开发中 / 邓祥柏|
|55|MESSAGE-054 交互式 HTML 报告节点|重试仍返回 50319，产物已保存但执行失败，未到预览交互|开发中 / 邓祥柏|

这些用例保留真实断言；缺陷仍存在时为 failed，不使用 xfail、不跳过。修复后实际通过就记 passed，标为待确认回归，不自动关闭工单。关联工单不等于每次失败都由同一 bug 导致，需结合阶段和证据判断。未运行或前置条件阻塞不能声称 bug 已复现。

新问题先写入本轮台账，不自动重复创建任务。用户授权提交时沿用 docs/task-cli-usage.md：所有新 bug 的任务进度为「开发中」，消息 App 负责人为邓祥柏，分组为「消息」。

## 测试数据

通过后定向清理本轮资源；失败、阻塞保留复现数据，持续执行任务先取消。审计记录、已结束会议的历史记录及平台管理的会话空间允许留存；不调用不支持的会话空间删除。活动会议仍须结束并验证 ended；会议历史允许留存不计清理失败。其他清理失败作为独立问题记录。凭据、登录状态不写入报告，不录制 trace/HAR/video。

离线报告回归验证（不访问平台）：

```powershell
.\.venv\Scripts\python.exe scripts/check_message_reporting.py
.\.venv\Scripts\python.exe scripts/check_execution_lifecycle.py
```

## 最近一次全量

2026-11-25 新版环境全量批次 `MESSAGE-FULL-RELEASE-20261125`：**92节点，78通过、9失败、5阻塞，0未执行**。适配新版入口并定向补测后，同节点最后一次实际结果合并为 **80通过、4失败、8阻塞**；此为跨批次视图，发布门禁失败。MESSAGE-033历史失败组合本轮通过；编辑正文实时同步、引用草稿刷新及HTML报告链路仍失败。3个办公Canvas正文核验和5个外部平台资源节点阻塞。通过资源清理，失败/阻塞资源保留，清理无异常。见[新版回归记录](message-release-retest-20261125.md)、[最新验收](message-latest-acceptance.md)、[原始全量HTML报告](../runs/MESSAGE-FULL-RELEASE-20261125/report.html)及[合并结果JSON](../runs/MESSAGE-RELEASE-CONSOLIDATED-20261125/latest-results.json)。

此前同日全量 `MESSAGE-FULL-20261125`：90节点、73通过、11失败、6阻塞，保留其历史结果；[早前问题台账](message-full-findings-20261125.md)。

历史全量：2026-11-24 批次 `MESSAGE-UNIFIED-20261124` 为 90 节点、69 通过、12 失败、9 阻塞，门禁失败；[历史台账](message-unified-findings-20261124.md) 保留当时结果，不倒改历史统计。

## 2026-11-24 用户确认的验收调整

- MESSAGE-033：明确 @ 一名 Agent 时，仅该 Agent 回复；此规则优先于群聊默认回复模式。@所有人仍校验全部 Agent。mentions（提及回复）模式必须 @ Agent 才回复：未 @ 的消息在12秒观察窗口内不得产生 Agent 回复或活动轮次，随后同群 @ 指定 Agent，验证真实完成回复，并再次检查原消息未被回复；不再要求额外的服务端唤醒决策终结证据。all/auto 的无 @ 分支继续按模式与 Leader 规则判断。
- MESSAGE-004：允许对这两个专用测试账号的已有关注关系执行取消关注、重新关注。记录原状态，核验两端关注/粉丝列表、我的关注、资料卡已装应用及取消关注；无论成功或失败，结束前恢复原关注状态并记录结果。
- MESSAGE-006：移除已不存在的群聊/全部筛选 tab 操作；通过搜索会话、群聊分组区域和实际会话 ID 核验名称命中及摘要。
- 消息主导航通过“消息导航”区域内入口定位；会话面板按当前“成员、定时任务、群公告、群设置”入口操作，Leader 使用当前名称。
- MESSAGE-045：结束后的会议历史按 allowed_retained 留存，不删除，不因留存判失败。
- MESSAGE-054（2026-11-26 用户更新）：读取非空文件夹后，真实生成并保存可下载的非空 HTML 文件即通过；消息预览、交互和最终回复不再作为通过门槛。无真实产物不通过。历史执行结论保留，重评单独标注。

以上调整后单独运行定向批次，原全量批次保留其当时的结果，不倒改历史统计。

2026-11-24 历史定向实跑：31个不同节点最后一次结果为30通过/1失败/0阻塞，MESSAGE-033策略矩阵18个组合最新均通过；MESSAGE-054增强交互报告后Agent返回50319，已保存HTML但未完成消息预览及交互。详见[HTML交互报告复测](message-html-interactive-20261124.md)、[补充复测](message-mentions-follow-20261124.md)。不与原全量统计混算。

## 2026-11-25 五项补充验证

[详细结果与证据](message-followup-20261125.md)。MESSAGE-003 双端我的朋友核验、MESSAGE-030 新群主权限验证通过；MESSAGE-033/054 已分别提交任务 54/55。MESSAGE-040 CAD 对照确认安装正常，前台能力按助手身份有差异；用户确认属于产品设定，历史能力对等失败属于用例预期有误，不记缺陷；超级助手安排指定自建助手执行独立指令通过。新增加 2 个 MESSAGE-040 节点，当前收集为 92；此前全量仍按其原始 90 节点统计。


## Agent 身份选择规则（2026-11-25 用户确认）

需要打开办公应用、操作前台工作台等能力的正向用例必须使用当前测试用户的超级 Agent（`GET /agents/super`，`super_agent_chat` fixture），不能以自建 Agent 缺少这些能力判缺陷。MESSAGE-040 的 DXF/DOCX/PPTX 打开及安装后 CAD 校验已采用该身份；保留应用窗口、编辑器加载、重开和源文件校验。Canvas 内容仍需实际可验证证据，身份修正不等于全链路通过。

文件读取、内容创作等自建 Agent 已支持的场景可继续使用专用自建 Agent；如后续场景依赖上述专属能力，也切换超级 Agent。超级 Agent 安排自建 Agent 执行指令的场景保留，派发由超级 Agent 发起，执行结果核对目标自建 Agent 的独立完成记录。

超级 Agent 的已有会话及历史保留，每条前台用例开启新话题；若存在运行中任务记阻塞。清理仅取消本用例发起的回合，并按既定规则处理专用测试数据。
