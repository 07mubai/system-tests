# 消息 App 五项补充验证记录

日期：2026-11-25（Asia/Shanghai）。执行环境：https://os-beta.zleap.com/，pre_release，pytest + Playwright Chromium。

本次按用户指定处理 MESSAGE-003、030、033、040、054。定向执行共 7 个节点：5 通过、2 失败；MESSAGE-033 使用已确认的全量失败证据提交工单，未再次执行。定向结果不与历史全量混算，也不代表全模块重新通过。

|功能|结论|本次核验与证据|
|---|---|---|
|MESSAGE-054 HTML 报告|失败，新增任务 55|重新执行一次仍返回 50319；HTML 已保存，但完整执行失败，未到消息预览、样式及交互验收。|
|MESSAGE-033 多 Agent 策略|确认缺陷，新增任务 54|双 Agent、all 模式、明确只 @ 一名 Agent，两名均回复。基于用户确认及 MESSAGE-FULL-20261125 的该参数分支证据提交。|
|MESSAGE-003 好友查看|本次 3 个节点通过|实际打开双端「通讯录 → 我的朋友」，验证普通成员、游客、跨企业账号的好友可见及持久关系。|
|MESSAGE-030 群主转让|本次 1 个节点通过|UI 转让后使用新群主登录身份，验证添加/移除测试成员、授予/撤销管理员；旧群主被拒绝；最终恢复原群主。|
|MESSAGE-040 CAD 与助手能力|能力差异符合产品设定；指定助手派发通过|同账号同 DXF：文件夹直接打开和超级助手打开成功，自建助手无法打开；超级助手实际安排指定自建助手执行另一条指令成功。|

## MESSAGE-054：重复返回 50319

批次：[MESSAGE-054-RECHECK-20261125](../runs/MESSAGE-054-RECHECK-20261125/report.html)。本轮非空文件夹 15759，Agent 2082，会话 2670，保存产物 3727，文件 QAM054215b90514-report.html，26,450 字节。

已核验生成文件存在，但 Agent 返回错误码 50319，完整链路判 failed。没有把“保存成功”当作通过，也没有把本次失败当作此前“链接不能点击”的独立复现。消息内预览、复杂样式和点击交互没有执行到，需修复后继续回归。

新任务 **55** 已创建并独立回读，任务清单 zleap-os v1.0 → 消息，进度 **开发中**，负责人 **邓祥柏**，优先级中，附失败截图。[任务 55 提交回执](../task-sync/20261125-MESSAGE-054/README.md)。原手工 HTML 链接问题任务 53 保持独立。

失败资源保留供回归；日志、页面截图和产物在本轮节点目录。

## MESSAGE-033：指定 @ 一名仍有两名回复

使用 [MESSAGE-FULL-20261125](../runs/MESSAGE-FULL-20261125/report.html) 的精确节点：

`tests/message/test_agent_strategy.py::test_agent_strategy_matrix[chromium-specific-all-two-agents]`

测试会话 2582，两个 Agent 2058、2059；触发消息只提及 2058，两名 Agent 均回复。其余 17 个参数组合在该次全量通过，不随这个工单一起标记。用户已确认此行为是缺陷。

新任务 **54** 已创建并独立回读，任务清单 zleap-os v1.0 → 消息，进度 **开发中**，负责人 **邓祥柏**，优先级中，附失败截图。[任务 54 提交回执](../task-sync/20261125-MESSAGE-033/README.md)。

工单映射已写入 support/message_known_bugs.py，只匹配该参数节点。保留真实断言，不使用 xfail，不因提交工单跳过；修复后依据实际运行结果判定。

## MESSAGE-003：实际在我的朋友查看

批次：[MESSAGE-003-030-VERIFIED-20261125](../runs/MESSAGE-003-030-VERIFIED-20261125/report.html)，本批合计 4 passed。好友相关 3 个节点：普通账号、游客、跨企业。

每个分支在双方各自的浏览器身份中实际打开「通讯录 → 我的朋友」，核对目标好友卡片并截图，再核对双方持久化关系。测试脚本不再仅凭好友接口结果判断页面可见。

本次普通账号与跨企业账号之间已有好友关系，已验证并保留既有关系，没有重复执行删除、重新申请或非好友拒绝分支。游客分支实际完成申请、接受、双端朋友可见后清理。本次通过范围不包含普通及跨企业账号的完整重新建交生命周期。

## MESSAGE-030：新群主权限

同上批次。通过 UI 转让群主后，新群主使用自己的登录浏览器查看群管理与转让入口。新群主身份的真实接口完成添加及移除测试 Agent 成员、授予及撤销管理员；旧群主添加/移除权限被拒绝。最后以新群主身份恢复原群主，再清理测试群和测试资源。

群主转让与入口检查通过 UI，增删成员和管理员变更通过新群主的认证接口执行。本次未逐个点击新群主的增删成员按钮，不把接口权限验证扩大表述为这些按钮交互全部通过。

## MESSAGE-040：排除 CAD 未安装，确认前台能力差异

批次：[MESSAGE-040-COMPARE-FINAL-20261125](../runs/MESSAGE-040-COMPARE-FINAL-20261125/report.html)，1 failed。对照账号相同、文件相同（真实 DXF，148 字节，production 3737）、CAD 安装及默认 .dxf 处理器相同。

|路径|实际结果|
|---|---|
|文件夹直接打开 DXF|CAD 窗口、真实 iframe 和 Canvas 可见|
|自建助手 2087，会话 2679|执行已 completed，但回复无前台操作入口，未打开 CAD|
|超级助手 1594，会话 1963|实际打开 CAD，真实 iframe 与 Canvas 可见|

超级助手打开窗口时其执行仍处于活动状态，本项仅确认前台打开结果，不宣称该轮最终完成。Canvas 可见也不能替代图纸实体内容正确性的人工核验。源文件字节未被改变。

在线解析的能力清单显示，自建助手缺少 `computer.observe`、`computer.act`、`computer.result`、`ui_control`、`workspace.get_state`，超级助手具备。在线工具目录分别为自建 498 项、超级 516 项。

本地 Go 源码可辅助解释该区别：`internal/services/agentdefaults/tools.go:22` 定义超级助手前台工具，`internal/services/agentassembly/agent_scope.go:66` 的 AllowsTool 对超级助手工具执行身份过滤，`internal/services/agentcapability/availability.go` 通过该范围过滤可用工具。本地源码版本不能代替线上部署版本证明；本结论主要依据线上能力清单和同账号实跑对照。

用户于 2026-11-25 补充确认：自建 Agent 缺少这些前台能力属于产品设定。因此可排除“新账号未安装 CAD”，此能力差异不记产品缺陷。历史对照批次的 failed 来自错误的能力对等预期，原始结果及 root 15783 证据留存，不改写为通过。后续所有依赖前台能力的正向场景使用当前用户的超级 Agent；040 未提交缺陷任务。

### 超级助手向指定自建助手派发指令

批次：[MESSAGE-040-DISPATCH-VERIFIED-20261125](../runs/MESSAGE-040-DISPATCH-VERIFIED-20261125/report.html)，1 passed。该节点断言通过，但统一报告的发布门禁仍为 blocked（implemented_assertions_with_coverage_gaps）；不代表 MESSAGE-040 全范围验收通过。

通过消息让超级助手安排本轮专用自建助手 2089（已有会话 2682）计算 347+586，返回专属标识 `DISPATCH-QAM040d93ad57bf 933`。核对目标 Agent 独立 replay 记录，出现新 turn `turn-12dfeb6a1db241b4bb899528fe64486e`，状态 completed，正文为正确结果及该标识。

通过依据是指定自建助手实际执行完成，不只是超级助手口头称已转交。本次验证的是一个当前账号拥有的自建助手及简单计算指令，未验证所有自建助手、跨所有者指令权限或把前台能力透传给子助手。该派发验证与前台能力范围分别验收；前述能力差异已按用户澄清归为产品设定。

## 脚本、清理与结果口径

- 好友页面核验：tests/message/test_contacts.py、test_extended.py；已有关系由 fixtures 识别并保留。
- 群主权限核验：tests/message/test_conversations.py。
- CAD 前台打开与指定助手派发：tests/message/test_capability_followup.py，统一 MESSAGE-040 收集。原自建/超级能力对等断言已移除，改为超级助手安装校验及真实 CAD 打开回归。
- CAD、Word、PPT 简易模式：tests/message/test_simple_mode.py 使用 super_agent_chat；由 /agents/super 获取当前用户的超级 Agent，保留已有会话历史，开启新话题隔离上下文。已有运行中的任务记阻塞，不干预；仅取消本用例触发的未结束回合。
- 已提交工单：support/message_known_bugs.py；参数分支隔离由 scripts/check_message_reporting.py 验证。
- 本轮通过场景清理记录均无异常，失败场景保留复现数据。既有超级助手会话、审计和平台管理的会话空间按既定规则留存，不尝试删除会话空间。

调试中曾遇到群主设置请求方法/枚举与 Agent replay 路由不匹配，均属于脚本适配失败；已修正并以 VERIFIED/FINAL 批次为最终业务判断，不把这些调试失败提交成产品缺陷。历史试跑目录保留原始结果。

当前统一清单收集为 **54 个功能组、92 个节点**；本次新增 CAD 对照与指定助手派发 2 个节点。只收集清单不登录，不产生业务数据。历史全量 MESSAGE-FULL-20261125 仍为 **90 节点：73 通过、11 失败、6 阻塞**，没有改写为本次定向结果。


## 产品设定修正后的定向验证（2026-11-25）

已移除“自建与超级 Agent 必须有相同前台能力”的正向预期。`super_agent_chat` 从当前用户获取超级 Agent，CAD/Word/PPT 简易模式用例统一使用该身份；超级助手派发指定自建助手的用例也复用此 fixture。

实际执行 [MESSAGE-040-SUPER-DESIGN-20261125](../runs/MESSAGE-040-SUPER-DESIGN-20261125/report.html)：**1 passed，30.12 秒**。CAD 安装及处理器检查、同一 DXF 的文件夹直接打开、超级 Agent 打开、编辑器表面加载及源字节未变断言通过。Canvas 具体图形内容没有可读接口，此节点不证明图形内容渲染完全正确；本轮也未重跑 Word/PPT 或完整 MESSAGE-040。

当前用户超级 Agent 1594、已有会话 1963 被复用，未登记为可删除测试资源。测试新触发的未结束回合已取消；专用 root 15794 已删除并清空，清理 issues 为空，已有会话历史保留。统一报告的发布门禁仍是 **blocked**（存在覆盖缺口），不能把此节点通过当作全量验收通过。

静态编译通过；报告机制离线检查 9 项通过；统一清单收集仍为 **92 节点**。历史全量和能力对照的原始结果不改写。MESSAGE-033/054 的既有任务 54/55 保持原结论。
