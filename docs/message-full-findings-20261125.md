# 消息 App 全量测试问题与阻塞记录（2026-11-25）

批次：`MESSAGE-FULL-20261125`；环境：`https://os-beta.zleap.com/`；阶段：`pre_release`；Python pytest + Playwright Chromium。耗时 2096.28 秒（34 分 56 秒），pytest 退出码 1。

## 执行结论

90 个测试节点已全部取得结果：**73 通过、11 失败、6 阻塞、0 普通跳过、0 未执行**。覆盖 54 个功能组，按组聚合为 40 通过、9 失败、5 阻塞。发布门禁为 **failed**。组内失败优先于阻塞，因此 MESSAGE-003 同时存在失败和阻塞分支时汇总为失败。

已提交缺陷继续使用真实断言，未设置 xfail，也未因已知 bug 跳过。HTML 链路执行失败已计为 failed。另 6 个缺少前置资源的节点保留 blocked；pytest 终端将其显示为 skipped，统一报告已按 `[BLOCKED]` 原因归类。通过结论仅覆盖脚本实际断言的功能分支。

- [HTML 执行报告](../runs/MESSAGE-FULL-20261125/report.html)
- [功能组与节点报告](../runs/MESSAGE-FULL-20261125/report.md)
- [原始统一结果](../runs/MESSAGE-FULL-20261125/results.json)
- [机器生成的问题台账](../runs/MESSAGE-FULL-20261125/issues.md)

## 失败节点（11）

|功能编号|测试链路|实际结果与判断|保留业务根目录 ID|证据|
|---|---|---|---|---|
|MESSAGE-036|文件夹引用草稿|刷新后“移除引用”入口消失，引用未保留。关联既有 task50。|15517|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_agent.py__test_folder_reference_insert_remove_and_draft_chromium_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_agent.py__test_folder_reference_insert_remove_and_draft_chromium_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_agent.py__test_folder_reference_insert_remove_and_draft_chromium_/ui-0-app-0.png)|
|MESSAGE-054|读取文件夹并生成交互式 HTML|非空源文件已读取，保存了 34,748 字节 HTML；Agent 执行以 50319 失败结束。消息预览、样式、交互断言未执行到。关联 task53 便于跟踪，但本轮不能独立证明“文件链接无法点击”再次复现。|15532|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/ui-0-app-0.png)|
|MESSAGE-033|两名 Agent，默认 all，指定 @ 一名|预期仅被 @ 的 Agent 回复，实际 2058、2059 两名均回复。策略矩阵其余 17 个组合通过；独立的群内模式、Leader、权限链路也通过。|15572|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-specific-all-two-agents_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-specific-all-two-agents_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_agent_strategy.py__test_agent_strategy_matrix_chromium-specific-all-two-agents_/ui-0-app-0.png)|
|MESSAGE-003|好友请求接受及双端关系|接收方点击接受后，发送方即时读取好友列表未看到接收方。脚本未等待接受响应或列表收敛，存在异步竞争，暂不能确认是产品缺陷。|15629|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_contacts.py__test_friend_request_revoke_accept_bidirectional_and_remove_chromium_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_contacts.py__test_friend_request_revoke_accept_bidirectional_and_remove_chromium_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_contacts.py__test_friend_request_revoke_accept_bidirectional_and_remove_chromium_/ui-0-app-0.png)|
|MESSAGE-004|关注及资料卡已装应用|关注/取消关注及原状态恢复完成；悬停“他安装的应用”后，带列表项的 tooltip 未显示。需复核悬停定位和当前 UI，未确定产品根因。|15630|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_contacts.py__test_profile_follow_both_directions_and_installed_app_list_chromium_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_contacts.py__test_profile_follow_both_directions_and_installed_app_list_chromium_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_contacts.py__test_profile_follow_both_directions_and_installed_app_list_chromium_/ui-0-app-0.png)|
|MESSAGE-013|消息发送、编辑、撤回实时同步|接收方编辑后的正文在 15 秒内未显示。关联既有 task51。|15656|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_conversations.py__test_realtime_send_edit_recall_without_reload_chromium_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_conversations.py__test_realtime_send_edit_recall_without_reload_chromium_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_conversations.py__test_realtime_send_edit_recall_without_reload_chromium_/ui-0-app-0.png)|
|MESSAGE-017|编辑取消、保存及持久化|保存编辑后接收方 15 秒内未出现新正文。关联既有 task51；“切换会话后刷新”是此前用户确认的现象，本轮未额外复核切换操作。|15662|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/ui-0-app-0.png)|
|MESSAGE-030|群主转让并恢复|确认后立即查询成员角色未看到所有权变更；页面快照已有“已将群主转让给…”事件，脚本缺少状态收敛等待，存在异步竞争，暂不能确认转让失败。未触发恢复分支，保留群供核查。|15678|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_conversations.py__test_transfer_owner_ui_and_restore_chromium_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_conversations.py__test_transfer_owner_ui_and_restore_chromium_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_conversations.py__test_transfer_owner_ui_and_restore_chromium_/ui-0-app-0.png)|
|MESSAGE-040|简易模式 CAD / DXF|等待后未打开应用窗口。当前夹具使用自建 AI 同事，回复明确提示打开应用需要超级助手权限；需调整 Agent 身份，不能据此认定 CAD 渲染故障。|15731|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_/ui-0-app-0.png)|
|MESSAGE-040|简易模式 Word / DOCX|等待后未打开应用窗口。同属自建 Agent 工具/权限配置问题；首次打开、重开及正文核验未执行到。|15734|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_/ui-0-app-0.png)|
|MESSAGE-040|简易模式 PPT / PPTX|等待后未打开应用窗口。同属自建 Agent 工具/权限配置问题；首次打开、重开及正文核验未执行到。|15737|[数据](../runs/MESSAGE-FULL-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_/data.json) · [页面](../runs/MESSAGE-FULL-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_/ui-0.txt) · [截图](../runs/MESSAGE-FULL-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_/ui-0-app-0.png)|

失败节点完整函数名：

- `tests/message/test_agent.py::test_folder_reference_insert_remove_and_draft[chromium]`
- `tests/message/test_agent.py::test_agent_reads_nonempty_folder_saves_and_reopens_html_report[chromium]`
- `tests/message/test_agent_strategy.py::test_agent_strategy_matrix[chromium-specific-all-two-agents]`
- `tests/message/test_contacts.py::test_friend_request_revoke_accept_bidirectional_and_remove[chromium]`
- `tests/message/test_contacts.py::test_profile_follow_both_directions_and_installed_app_list[chromium]`
- `tests/message/test_conversations.py::test_realtime_send_edit_recall_without_reload[chromium]`
- `tests/message/test_conversations.py::test_edit_cancel_save_and_persist[chromium]`
- `tests/message/test_conversations.py::test_transfer_owner_ui_and_restore[chromium]`
- `tests/message/test_simple_mode.py::test_simple_mode_agent_opens_office_file_and_reopens[chromium-cadcraft-dxf]`
- `tests/message/test_simple_mode.py::test_simple_mode_agent_opens_office_file_and_reopens[chromium-wordcraft-docx]`
- `tests/message/test_simple_mode.py::test_simple_mode_agent_opens_office_file_and_reopens[chromium-deckcraft-pptx]`

HTML 回归产物：[generated-report.html](../runs/MESSAGE-FULL-20261125/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/generated-report.html)。这是失败回合保存的产物，不能替代消息内实际打开和交互的验收。

## 前置条件阻塞（6）

|功能编号|阻塞原因|处理边界|证据|
|---|---|---|---|
|MESSAGE-003|跨企业候选账号均已有好友或请求关系，没有可用的独立关系测试组合。游客分支已通过。|保留已有关系；根目录 15690 留存。需提供无既有关系的组合或明确允许重置关系。|[节点记录](../runs/MESSAGE-FULL-20261125/tests_message_test_extended.py__test_cross_scope_friend_request_and_single_access_chromium-cross_/data.json)|
|MESSAGE-049|缺少已授权的飞书、钉钉或企业微信专用测试群及绑定资源。|未进行外部绑定或消息发送；待补充该分支前置资源。|[问题台账](../runs/MESSAGE-FULL-20261125/issues.md)|
|MESSAGE-050|缺少已授权的飞书、钉钉或企业微信专用测试群及绑定资源。|未进行外部绑定或消息发送；待补充该分支前置资源。|[问题台账](../runs/MESSAGE-FULL-20261125/issues.md)|
|MESSAGE-051|缺少已授权的飞书、钉钉或企业微信专用测试群及绑定资源。|未进行外部绑定或消息发送；待补充该分支前置资源。|[问题台账](../runs/MESSAGE-FULL-20261125/issues.md)|
|MESSAGE-052|缺少已授权的飞书、钉钉或企业微信专用测试群及绑定资源。|未进行外部绑定或消息发送；待补充该分支前置资源。|[问题台账](../runs/MESSAGE-FULL-20261125/issues.md)|
|MESSAGE-053|缺少已授权的飞书、钉钉或企业微信专用测试群及绑定资源。|未进行外部绑定或消息发送；待补充该分支前置资源。|[问题台账](../runs/MESSAGE-FULL-20261125/issues.md)|

## 本轮已通过的主要链路

- 游客及超管通讯录视野、游客好友/单聊分支、应用分享卡片、资料卡打开及复用单聊。
- 同账号多端 read 事件、角色实时授予/收回、AI 提及候选及全过滤边界、多级回复、撤回、会话搜索及设置权限。
- 250 条真实历史消息的完整分页及无重复校验、页面滚动和回到最新；单条/合并转发、表情、成员及全员提及通知。
- 群附件、图片转换及下载字节核验、双用户打开 Markdown、私人动态分享/点赞/评论/删除。
- 任务清单创建/指派/优先级/评论/完成、通知跳转、便签打开及重开、会议邀请/旁听/转写/结束/纪要、项目成员同步及群聊。
- Agent 策略矩阵 18 个组合中 17 个通过，群内 AI 模式、Leader 和成员权限独立链路通过。

## 数据清理与留存

清理台账共 95 条：73 条 `deleted_and_purged`、12 条 `retained_for_regression`、10 条 `revoked_and_verified`；`cleanup_issues=[]`。12 个保留根目录对应 11 个失败节点及 1 个跨企业关系阻塞节点。MESSAGE-004 的原关注状态已恢复。

按既定规则定向清理成功用例资源，失败和相关阻塞保留复现数据；审计、平台管理的会话空间及已结束会议历史允许留存。未调用不支持的会话空间删除。上述清理状态不表示平台全部历史会话和审计已删除。

- [清理与留存台账](../runs/MESSAGE-FULL-20261125/cleanup.json)

## 后续处理依据

本轮未自动新建或重复提交工单。task50、task51、task53 保持既有工单关联；新问题先记录台账。若后续授权提交，沿用 zleap-os v1.0 → 消息、进度“开发中”、负责人邓祥柏。

优先复核好友接受及群主转让的异步等待、已装应用 hover 定位，并将办公应用打开链路调整到具备相应权限的超级助手后复测。任何修订和复测均应另建批次，保留本次全量原始结果。
