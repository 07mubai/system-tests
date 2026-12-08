# 消息 App 最新自动化验收记录

日期：2026-11-24。测试环境：https://os-beta.zleap.com/；阶段：`pre_release`。框架：Python pytest + Playwright Chromium。

**当前 90 项验收汇总：72 通过、5 失败、13 阻塞，发布门禁未通过。** 其中 4 项业务断言失败，1 项会议历史清理问题。本报告合并 11 月 23 日全量基线、11 月 24 日定向补跑，以及用户确认空间规则后的历史结果重新判定；不是本日重新执行全量。

## 本次空间规则修正

按用户确认：群聊会话空间无删除入口，成员单聊不展示会话空间，Agent 空间不支持用户删除。系统空间继续存在属于平台管理的生命周期，不作为自动化清理失败，也不作为产品缺陷。

旧脚本的实际行为是：删除本项专用单聊记录与 Agent 后，GET 查询关联空间；只要空间仍存在就报错。群聊通用清理还携带 `keep_space=false`，Agent home_space 也曾进入普通空间清理列表。此前“不会直接删除系统空间”的描述不完整，在此更正。

已修改代码：

- 会话空间、Agent home_space 明确排除直接 DELETE 和 purge，并写入账本。
- 清理本项专用群聊时，解散群聊使用 `keep_space=true`；删除会话记录与删除空间分别处理。
- 测试创建的普通业务文件夹、已登记文件、任务和其他支持删除的业务资源继续按账本清理。
- 业务失败/阻塞的复现数据保留；审计数据允许平台留存。

历史 10 个 teardown 失败节点均包含这条错误的空间判断，其中 9 个没有其他清理错误，按原业务阶段已通过的证据重新判定；MESSAGE-045 仍保留会议 20 已结束但历史记录缺少清理契约的问题。MESSAGE-039 现已有本次实际补跑通过的结果。其余历史重新判定不是重新执行，逐项保留 original_result 和 acceptance_reassessment。

## 本次定向实跑：5 项

批次：[MESSAGE-LIFECYCLE-20261124](../runs/MESSAGE-LIFECYCLE-20261124/report.md)。本批次 **3 通过、2 失败，清理错误为 0**。

|功能|结果|证据|
|---|---|---|
|MESSAGE-017 编辑|失败于接收端正文实时更新|群聊 2361，消息 574477；发送前已确认接收端看到原消息，保存 HTTP 200（约 63ms），发送方正文约 94ms 更新；接收方侧栏摘要已更新，正文 15 秒仍旧。接口正文已保存，edited_flag=1。|
|MESSAGE-013 收发编辑撤回实时同步|失败于接收端编辑同步|群聊 2360；接收方先看到原文，编辑后侧栏更新、正文仍旧。后续撤回步骤因失败未执行。|
|MESSAGE-018 撤回|通过|接收方先看到消息，再执行本人撤回、禁止他人撤回、接收方正文和搜索不可见检查。|
|MESSAGE-039 删除 Agent 后前端禁发|通过|前端禁发提示和输入框不可编辑符合确认口径；关联空间按平台管理留存，清理无错误。|
|MESSAGE-013 角色实时事件|通过|授予/撤销角色的实时事件和权限校验通过，清理无错误。|

MESSAGE-017 是发送后编辑，MESSAGE-018 是撤回，均为两名普通成员的群聊，无 Agent。发送方聊天正文更新正常，不能描述成编辑功能整体失败；当前失败明确定位为另一账号接收端的聊天正文同步。成员单聊尚未由这两项用例覆盖，撤回不适用于 Agent 对话。

MESSAGE-017 本次证据：[脱敏账本](../runs/MESSAGE-LIFECYCLE-20261124/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/data.json)、[发送方截图](../runs/MESSAGE-LIFECYCLE-20261124/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/ui-0-app-0.png)、[接收方截图](../runs/MESSAGE-LIFECYCLE-20261124/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/ui-1-app-0.png)。失败复现数据保留。

MESSAGE-017 / MESSAGE-013 已合并登记至 beta.zexrtq.com → zleap-os v1.0（清单 1）→ 消息（分组 13），任务 **51**，优先级中。描述已补充用户实测“需要切换下会话就会刷新”，并区分用户反馈与本次自动化证据；发送方/接收方截图及脱敏诊断摘要共 3 个附件已回读确认。详见 [提交回执](../task-sync/20261124-MESSAGE-017/README.md)。

## 当前仍失败的节点

|编号|现象|最新来源|
|---|---|---|
|MESSAGE-013|另一账号接收端编辑消息后正文 15 秒未更新。|MESSAGE-LIFECYCLE-20261124|
|MESSAGE-017|发送方编辑正常；接收方正文实时更新失败。与 MESSAGE-013 是相同现象，不计为两个独立缺陷。|MESSAGE-LIFECYCLE-20261124|
|MESSAGE-033|all 模式、双 Agent、只 @ 一个时，180 秒内仅被 @ 的 Agent 回复。会话 2259，触发消息 573835，Agent 1925/1926。|11 月 23 日来源批次，本次未重跑。|
|MESSAGE-036|刷新后文字草稿保留，文件夹引用卡片及“移除引用”按钮丢失。|MESSAGE-ADJUSTED-20261124|
|MESSAGE-045|会议 20 已结束；历史记录尚无已确认的清理方法。系统空间不再是失败原因。|11 月 23 日补跑，按新空间规则重新判定。|

MESSAGE-036 已登记 beta.zexrtq.com → zleap-os v1.0（清单 1）→ 消息（分组 13），任务 **50**，附件 62、63，已回读确认；本次未重复提交。该正式环境仅用于已授权的缺陷登记，未在其执行业务测试。

13 项阻塞为：既有好友/申请关系 1 项、已有关注关系 1 项、Agent 不唤醒缺少终态证据 2 项、Canvas 正文验收 4 项、外部群配置/授权 5 项。详见 [当前阻塞清单](message-expanded-blockers-20261124.md)。

## 结果与历史

- [当前逐项验收汇总](../runs/MESSAGE-LIFECYCLE-RECONCILED-20261124/report.md)；[JSON 原始来源及重新判定依据](../runs/MESSAGE-LIFECYCLE-RECONCILED-20261124/results.json)。
- [本次真实运行清理账本](../runs/MESSAGE-LIFECYCLE-20261124/cleanup.json)。三个通过节点的业务清理无错误，两个失败节点主动保留复现数据。
- [修正规则前汇总](../runs/MESSAGE-ADJUSTED-RECONCILED-20261124/report.md)：63 通过、14 失败、13 阻塞，是旧口径历史记录，不能作为当前结论。
- 六个重复历史时间占位已移除，不计通过也不计阻塞。账号、密码、Token 和登录状态不写入报告。

## 再次执行

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --headed
```

正式环境须每轮由用户指定目标后再执行；运行目录不可复用。[覆盖边界](message-automation-coverage.md)。

## Bug 提交默认规则（2026-11-24）

所有新 bug 创建时任务进度设为「开发中」；消息 App bug 负责人设为邓祥柏。任务 50（MESSAGE-036）和任务 51（MESSAGE-017 / MESSAGE-013）已回读确认满足这两项。操作步骤见 [Bug 提交执行流程](task-cli-usage.md)，本次字段核验记录保存在各工单目录的 defaults-verified-task.json。
