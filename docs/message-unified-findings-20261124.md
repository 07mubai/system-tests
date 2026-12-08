# 消息 App 统一全量问题与阻塞记录

日期：2026-11-24；环境：`https://os-beta.zleap.com/`；阶段：`pre_release`。

批次：`MESSAGE-UNIFIED-20261124`。90个测试节点全部获得结果：**69通过、12失败、9阻塞、0跳过、0未执行**。54个功能组聚合为38通过、9失败、7阻塞。耗时38分43秒，发布门禁失败。

本文件对原始证据作人工归类，不更改本轮结果。已提交缺陷继续执行真实断言，仍复现则失败；没有使用 xfail、跳过或强制失败。其他执行失败与前置适配问题保持原始 failed，后续调整后另开批次复测。

终端 pytest 的70 passed指业务 call 通过，其中会议节点 teardown 清理报错；最终按节点汇总为69 passed、12 failed、9 blocked。清理异常台账另有1条，已包含在12个失败节点中，不能重复相加。

## 后续确认与定向复测更正

用户已确认：只 @ 一名 Agent 时仅其回复属于正常行为；会议历史不清理。下文原始失败保留当时执行事实，MESSAGE-033 对应策略失败已确认为旧预期错误，MESSAGE-045 历史清理失败已按留存规则修正。页面入口、清除 Leader、AI 同事详情页创建前置也已适配并补跑通过。

2026-11-24 后续31个不同节点最新结果为27通过/4阻塞，详见 [本轮定向复测](message-ui-rules-20261124.md)。这是定向补跑，不倒改本文90节点全量统计；已提交task50/task51本轮未重跑。

## 已提交缺陷

- task50：MESSAGE-036，文件夹引用草稿刷新后丢失。
- task51：MESSAGE-013、MESSAGE-017，接收方聊天正文编辑后未实时同步；“需要切换会话就会刷新”为用户实测反馈，已写入描述。
- 两个工单均沿用「开发中 / 消息分组 / 邓祥柏」。本轮未自动新建或重复提交工单。

## 失败节点（12项）

### MESSAGE-036 — 已提交缺陷 task50

节点：`tests/message/test_agent.py::test_folder_reference_insert_remove_and_draft[chromium]`。

刷新后文件夹引用丢失，无法找到“移除引用”。

后续：修复后复测草稿刷新、移除及持久化；保持失败。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent.py__test_folder_reference_insert_remove_and_draft_chromium_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent.py__test_folder_reference_insert_remove_and_draft_chromium_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent.py__test_folder_reference_insert_remove_and_draft_chromium_/ui-1.txt)

### MESSAGE-054 — 预览提示适配

节点：`tests/message/test_agent.py::test_agent_reads_nonempty_folder_saves_and_reopens_html_report[chromium]`。

非空文件夹读取、HTML生成保存、来源事实及计算内容已核验；打开预览时停在“设备性能可能不足/仍然继续”提示，等待 Wordcraft iframe 超时。

后续：适配性能提示后复测预览及重开；generated-report.html 已保留，不能描述为报告未生成。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/ui-1.txt)；[生成的HTML](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/generated-report.html)

### MESSAGE-033 — 业务断言失败，待定位

节点：`tests/message/test_agent_strategy.py::test_agent_strategy_matrix[chromium-specific-all-two-agents]`。

all 回复模式下配置两名 Agent，只 @ 一名；180秒后仅1974完成回复，期望1974、1975均回复。

后续：核对策略配置、唤醒事件和服务日志；未新建工单，保留复现数据。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-specific-all-two-agents_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-specific-all-two-agents_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-specific-all-two-agents_/ui-1.txt)

### MESSAGE-006 — 页面入口适配

节点：`tests/message/test_conversations.py::test_conversation_name_search_filters_and_summary[chromium]`。

脚本查找名为“群聊”的 tab 超时；本轮页面使用分组 region，未出现该 tab。

后续：按现有会话列表入口调整定位后复测搜索/筛选，暂不认定产品缺陷。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_conversation_name_search_filters_and_summary_chromium_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_conversation_name_search_filters_and_summary_chromium_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_conversation_name_search_filters_and_summary_chromium_/ui-1.txt)

### MESSAGE-013 — 已提交缺陷 task51

节点：`tests/message/test_conversations.py::test_realtime_send_edit_recall_without_reload[chromium]`。

发送方编辑后，接收方聊天正文在15秒内未实时更新。用户反馈切换会话后会刷新，已写入工单；本轮自动化证据为等待超时。

后续：修复后双账号复测；编辑、撤回适用于成员/群聊，不套用到 Agent 对话。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_realtime_send_edit_recall_without_reload_chromium_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_realtime_send_edit_recall_without_reload_chromium_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_realtime_send_edit_recall_without_reload_chromium_/ui-1.txt)

### MESSAGE-017 — 已提交缺陷 task51

节点：`tests/message/test_conversations.py::test_edit_cancel_save_and_persist[chromium]`。

发送方编辑后，接收方聊天正文在15秒内未实时更新。用户反馈切换会话后会刷新，已写入工单；本轮自动化证据为等待超时。

后续：修复后双账号复测；编辑、撤回适用于成员/群聊，不套用到 Agent 对话。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/ui-1.txt)

### MESSAGE-026 — 页面入口适配

节点：`tests/message/test_conversations.py::test_group_name_announcement_and_panel[chromium]`。

群面板实际为“定时任务”，脚本查找“任务”tab 超时。

后续：适配实际 tab 名称后补跑剩余断言。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_group_name_announcement_and_panel_chromium_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_group_name_announcement_and_panel_chromium_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_conversations.py__test_group_name_announcement_and_panel_chromium_/ui-1.txt)

### MESSAGE-040 — Agent 身份/能力前置待适配

节点：`tests/message/test_simple_mode.py::test_simple_mode_agent_opens_office_file_and_reopens[chromium-cadcraft-dxf]`。

目标 CAD/Word/PPT 应用窗口90秒未出现。Agent 回复仅用户自己的超级助手能打开工作台应用。当前 agent_chat 创建自定义AI同事，存在测试身份与场景不匹配风险；文件存在且应用已安装。

后续：确认超级助手入口并调整前置身份后复测；本轮原始 failed 保留，不能据此断定三款应用均有缺陷。首次打开失败，重开验收未执行。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_/ui-1.txt)

### MESSAGE-040 — Agent 身份/能力前置待适配

节点：`tests/message/test_simple_mode.py::test_simple_mode_agent_opens_office_file_and_reopens[chromium-wordcraft-docx]`。

目标 CAD/Word/PPT 应用窗口90秒未出现。Agent 回复仅用户自己的超级助手能打开工作台应用。当前 agent_chat 创建自定义AI同事，存在测试身份与场景不匹配风险；文件存在且应用已安装。

后续：确认超级助手入口并调整前置身份后复测；本轮原始 failed 保留，不能据此断定三款应用均有缺陷。首次打开失败，重开验收未执行。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_/ui-1.txt)

### MESSAGE-040 — Agent 身份/能力前置待适配

节点：`tests/message/test_simple_mode.py::test_simple_mode_agent_opens_office_file_and_reopens[chromium-deckcraft-pptx]`。

目标 CAD/Word/PPT 应用窗口90秒未出现。Agent 回复仅用户自己的超级助手能打开工作台应用。当前 agent_chat 创建自定义AI同事，存在测试身份与场景不匹配风险；文件存在且应用已安装。

后续：确认超级助手入口并调整前置身份后复测；本轮原始 failed 保留，不能据此断定三款应用均有缺陷。首次打开失败，重开验收未执行。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_/ui-1.txt)

### MESSAGE-045 — 清理异常

节点：`tests/message/test_workflows.py::test_meeting_invite_listener_transcript_end_and_minutes[chromium]`。

会议邀请、旁听、转写、结束及纪要业务断言通过；teardown 因会议21已结束但当前测试契约无支持的历史记录删除方式而失败。

后续：确认会议历史记录的支持清理方式或留存规则。本轮按失败计；与会话空间清理无关，会议已结束。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_workflows.py__test_meeting_invite_listener_transcript_end_and_minutes_chromium_/data.json)

### MESSAGE-033 — 页面入口适配

节点：`tests/message/test_workflows.py::test_group_ai_reply_modes_leader_and_member_permissions[chromium]`。

前面的 all/mentions/auto 设置与刷新持久化通过；后续查找“主 Agent”超时，实际入口为“Leader”。

后续：适配 Leader 入口后复测成员权限，后续未执行断言不能算通过。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_workflows.py__test_group_ai_reply_modes_leader_and_member_permissions_chromium_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_workflows.py__test_group_ai_reply_modes_leader_and_member_permissions_chromium_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_workflows.py__test_group_ai_reply_modes_leader_and_member_permissions_chromium_/ui-1.txt)

## 阻塞节点（9项）

### MESSAGE-033 — 验收证据不足

节点：`tests/message/test_agent_strategy.py::test_agent_strategy_matrix[chromium-none-mentions-one-agent]`。

未 @ Agent 的 mentions 分支12秒内无回复，但缺少服务端已完成唤醒决策的权威证据，不能据此证明后续不会唤醒。

后续：补充可读取的决策终结事件/记录，再验证禁止唤醒；当前保持阻塞。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-none-mentions-one-agent_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-none-mentions-one-agent_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-none-mentions-one-agent_/ui-1.txt)

### MESSAGE-033 — 验收证据不足

节点：`tests/message/test_agent_strategy.py::test_agent_strategy_matrix[chromium-none-mentions-two-agents]`。

未 @ Agent 的 mentions 分支12秒内无回复，但缺少服务端已完成唤醒决策的权威证据，不能据此证明后续不会唤醒。

后续：补充可读取的决策终结事件/记录，再验证禁止唤醒；当前保持阻塞。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-none-mentions-two-agents_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-none-mentions-two-agents_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-none-mentions-two-agents_/ui-1.txt)

### MESSAGE-004 — 账号前置阻塞

节点：`tests/message/test_contacts.py::test_profile_follow_both_directions_and_installed_app_list[chromium]`。

账号已有关注关系，需保留，无法完整执行创建/取消关注闭环。

后续：提供无既有关注关系的专用测试账号，或确认可重置关系后复测。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_contacts.py__test_profile_follow_both_directions_and_installed_app_list_chromium_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_contacts.py__test_profile_follow_both_directions_and_installed_app_list_chromium_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_contacts.py__test_profile_follow_both_directions_and_installed_app_list_chromium_/ui-1.txt)

### MESSAGE-003 — 账号前置阻塞

节点：`tests/message/test_extended.py::test_cross_scope_friend_request_and_single_access[chromium-cross]`。

提供的跨企业候选均存在好友或申请关系，需保留既有关系。游客分支本轮通过。

后续：补充无既有好友/申请关系的跨企业专用账号后复测。

证据：[资源账本](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_extended.py__test_cross_scope_friend_request_and_single_access_chromium-cross_/data.json)；[发送端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_extended.py__test_cross_scope_friend_request_and_single_access_chromium-cross_/ui-0.txt)；[接收端页面](../runs/MESSAGE-UNIFIED-20261124/tests_message_test_extended.py__test_cross_scope_friend_request_and_single_access_chromium-cross_/ui-1.txt)

### MESSAGE-049 — 外部接入阻塞

节点：`tests/message/test_external.py::test_external_group_authorized_resources_required[MESSAGE-049]`。

缺少明确授权的专用飞书/钉钉/企微测试群和接入前置；当前为阻塞占位，尚无外部群端到端实现。

后续：补齐平台接入、专用测试群及授权后实现并执行对应链路。

证据：本轮 [issues.json](../runs/MESSAGE-UNIFIED-20261124/issues.json) 中的原因及阶段记录。

### MESSAGE-050 — 外部接入阻塞

节点：`tests/message/test_external.py::test_external_group_authorized_resources_required[MESSAGE-050]`。

缺少明确授权的专用飞书/钉钉/企微测试群和接入前置；当前为阻塞占位，尚无外部群端到端实现。

后续：补齐平台接入、专用测试群及授权后实现并执行对应链路。

证据：本轮 [issues.json](../runs/MESSAGE-UNIFIED-20261124/issues.json) 中的原因及阶段记录。

### MESSAGE-051 — 外部接入阻塞

节点：`tests/message/test_external.py::test_external_group_authorized_resources_required[MESSAGE-051]`。

缺少明确授权的专用飞书/钉钉/企微测试群和接入前置；当前为阻塞占位，尚无外部群端到端实现。

后续：补齐平台接入、专用测试群及授权后实现并执行对应链路。

证据：本轮 [issues.json](../runs/MESSAGE-UNIFIED-20261124/issues.json) 中的原因及阶段记录。

### MESSAGE-052 — 外部接入阻塞

节点：`tests/message/test_external.py::test_external_group_authorized_resources_required[MESSAGE-052]`。

缺少明确授权的专用飞书/钉钉/企微测试群和接入前置；当前为阻塞占位，尚无外部群端到端实现。

后续：补齐平台接入、专用测试群及授权后实现并执行对应链路。

证据：本轮 [issues.json](../runs/MESSAGE-UNIFIED-20261124/issues.json) 中的原因及阶段记录。

### MESSAGE-053 — 外部接入阻塞

节点：`tests/message/test_external.py::test_external_group_authorized_resources_required[MESSAGE-053]`。

缺少明确授权的专用飞书/钉钉/企微测试群和接入前置；当前为阻塞占位，尚无外部群端到端实现。

后续：补齐平台接入、专用测试群及授权后实现并执行对应链路。

证据：本轮 [issues.json](../runs/MESSAGE-UNIFIED-20261124/issues.json) 中的原因及阶段记录。

## 数据留存与复测

通过用例按资源账本定向清理；失败与阻塞的复现资源保留，活动任务应先停止。审计记录和平台管理的群聊/单聊/Agent会话空间允许留存，空间存在不作为清理失败。会议21历史记录清理限制单列。具体资源及清理结果以本轮 data.json、cleanup.json 为准。

后续优先处理页面入口、性能提示和超级助手身份适配，再复测相应节点；业务失败核对服务端事件；账号和外部群前置等待补齐。每次使用新的运行目录，历史证据不覆盖。

关联：[最新验收](message-latest-acceptance.md) · [统一执行流程](message-unified-execution.md) · [机器问题台账](../runs/MESSAGE-UNIFIED-20261124/issues.json) · [清理台账](../runs/MESSAGE-UNIFIED-20261124/cleanup.json)。

## 报告链接核对

两个通过节点的技术路径被凭据脱敏替换，现已复制为摘要证据目录，并修正results.json和test-plan.json中的证据路径。原始文件保留，执行状态、断言及统计没有变化。详见 [路径调整记录](../runs/MESSAGE-UNIFIED-20261124/artifact-path-adjustments.json)。报告层新增对应离线回归检查。
