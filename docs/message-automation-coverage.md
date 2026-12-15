# 消息模块自动化覆盖说明

日期：2026-12-07（更新入口迁移与当前验收范围）；目标：仅测试环境 https://os-beta.zleap.com/。

本轮以 pytest + Python Playwright 同步 API 执行，使用独立 Chromium 浏览器上下文、专用测试成员，以及权限分支所需的游客和超管账号。界面操作结合真实 HTTP 数据核验；无消息/Agent 成功响应伪造。验证码登录按用户要求排除。

49 个功能组是当前自动化验收范围，不等于全部业务分支已自动化。下面列出实际代码位置和边界。最终实跑结果见 message-latest-acceptance.md；2026-11-26 按用户要求，外部群 MESSAGE-049～053 转为手工验证并移出自动化及门禁，详见 [手工范围](../manual/message-external-groups.md)。历史运行统计保留原样。

|功能组|功能|代码（tests/message/）|本版覆盖与限制|
|---|---|---|---|
|MESSAGE-001|消息入口与窗口|`test_conversations.py:10` `test_window_close_reopen_and_minimize`|UI 关闭重开、最小化恢复；新手引导自动跳过。|
|MESSAGE-002|通讯录与组织可见范围|`test_contacts.py` `test_organization_breadcrumb_member_profile_and_contact_sections`；`test_extended.py` `test_directory_role_visibility`|企业组织/部门/成员资料及联系人栏目；普通成员、超管、游客分别执行。2026-12-07新版通讯录保留企业成员分类；游客必须无组织数据、无部门子树、无成员详情，接口仍需限制访问。|
|MESSAGE-003|好友生命周期与沟通限制|`test_contacts.py:42` `test_friend_request_revoke_accept_bidirectional_and_remove`|UI 申请/接受，API 撤销/删除及双端好友列表；新增 test_cross_scope_friend_request_and_single_access：非好友禁止、申请/接受、双向好友及跨组织单聊；游客账号从两列格式读取，原有关系保留。 **2026-11-25补充：实际进入双方通讯录→我的朋友核对卡片并截图；普通/跨企业既有关系保留，本次未重复申请生命周期；游客新建申请接受及清理通过。**|
|MESSAGE-004|关注、资料卡与应用卡片|`test_contacts.py:80` `test_profile_follow_both_directions_and_installed_app_list`|UI 关注/取消及已装应用，API 双向关系；新增 test_application_share_card_persist_receive_and_open：真实接口分享应用到专用群，双端卡片、重新打开会话及打开便签；资料卡分享弹窗完整发送流程尚未覆盖。|
|MESSAGE-005|创建、复用与删除单聊|`test_contacts.py:109` `test_dedicated_agent_single_reuses_conversation_and_delete_contract`|专用 Agent 单聊复用/删除接口，群聊不能按单聊删除；新增 test_user_profile_opens_and_reuses_single：资料卡发消息、会话复用；新建时收发核验，已有单聊只读保留。|
|MESSAGE-006|会话列表、筛选与名称搜索|`test_conversations.py:19` `test_conversation_name_search_filters_and_summary`|名称搜索、筛选入口、真实消息摘要；全部排序/分页未覆盖。 **2026-11-24全量：本轮查找“群聊”tab超时，页面使用分组region，需入口适配后复测。**|
|MESSAGE-007|草稿持久化|`test_conversations.py:29` `test_draft_survives_switch_and_reload`|文本草稿切换及刷新持久化；引用草稿另见036。|
|MESSAGE-008|置顶与免打扰|`test_conversations.py:39` `test_mute_pin_ui_persistence_and_personal_scope`|置顶/免打扰 UI 保存、刷新和账号隔离；通知抑制未覆盖。|
|MESSAGE-009|未读、已读与多端同步|`test_conversations.py:49` `test_read_receipt_for_actual_receiver`|双账号真实接收及已读回执；新增 test_same_account_other_device_read_event：同账号三个上下文，实际未读、WebSocket read_receipt.updated、另一端未读角标消失。|
|MESSAGE-010|清空聊天记录|`test_conversations.py:58` `test_clear_history_is_personal_and_new_messages_arrive`|清空仅当前账号生效，对端保留且新消息可到。|
|MESSAGE-011|文本发送、换行与长度边界|`test_conversations.py:69` `test_text_send_unicode_and_shift_enter`|中文/英文/emoji、Shift+Enter 多行及落库；10000字边界未覆盖。|
|MESSAGE-012|消息渲染与内容安全|`test_conversations.py:79` `test_literal_html_does_not_execute`|HTML 特殊内容不执行；全部 Markdown 样式未覆盖。|
|MESSAGE-013|实时与多端消息同步|`test_conversations.py:91` `test_realtime_send_edit_recall_without_reload`|双账号发送、编辑、撤回实时同步；新增 test_role_realtime_grant_and_revoke：授予/撤销管理员，WebSocket conversation.member_changed、成员角色及权限即时生效；UI 管理员徽标未单独断言。|
|MESSAGE-014|断网发送与恢复|`test_conversations.py:101` `test_offline_send_then_restore_no_duplicate`|浏览器局部断网注入、恢复及消息数量；真实服务端故障未覆盖。|
|MESSAGE-015|@成员、@所有人与提醒|`test_message_content.py:38` `test_mentions_persist_and_notify_actual_receiver`|@成员、@所有人参数化，落库对象及接收者提醒；新增 AI 候选选择、准确 mention 对象和真实完成回复；全部过滤后候选关闭、纯文本发送不产生 mention。|
|MESSAGE-016|引用回复|`test_conversations.py:111` `test_reply_links_exact_original_message`|回复关联准确原消息；新增 test_multilevel_reply_keeps_immediate_parent_after_reload：连续三级回复，逐级父消息关联及刷新后持久化。|
|MESSAGE-017|消息编辑|`test_conversations.py` `test_edit_cancel_save_and_persist`|两名普通成员群聊（无 Agent）发送后编辑取消、保存、接收端显示及刷新持久化；成员单聊尚未覆盖。2026-11-24 按用户要求复用原用例，删除新增三个历史时间占位项。|
|MESSAGE-018|消息撤回及权限|`test_conversations.py` `test_recall_self_and_forbid_other_user`|两名普通成员群聊（无 Agent）发送后本人撤回、禁止他人撤回、对端及搜索不可见；Agent 对话不适用，成员单聊尚未覆盖。2026-11-24 按用户要求复用原用例，删除新增三个历史时间占位项。|
|MESSAGE-019|表情回复与复制|`test_message_content.py:56` `test_reaction_add_remove_persist_and_copy_text`|表态增删及持久化、复制文字。|
|MESSAGE-020|逐条、合并与多选转发|`test_message_content.py:76` `test_multiselect_forward_targets_content_and_order`|逐条/合并转发，目标、顺序及源内容；所有跨会话类型未覆盖。|
|MESSAGE-021|历史分页与会话内搜索|`test_conversations.py:139` `test_history_cursor_and_literal_keyword_search`|API 游标与关键词搜索，UI 历史入口；新增 test_large_history_real_scroll_and_cursor_integrity：250条真实消息、API分页不重漏、UI向上滚动触发多页、首末消息可见与DOM去重。|
|MESSAGE-022|附件、图片的发送与暂存|`test_message_content.py:103` `test_group_attachment_immediate_send_receiver_and_conversation_space`|实际文件发送、双端接收与会话空间归属；全部类型/大小边界未覆盖。|
|MESSAGE-023|图片预览与下载|`test_message_content.py:111` `test_image_preview_transform_download_and_bytes`|实际 PNG 预览、变换、下载字节；全部图片格式未覆盖。|
|MESSAGE-024|文件预览、保存和另存|`test_message_content.py:127` `test_both_users_open_nonempty_markdown_attachment`|两端打开非空 Markdown 附件；全办公类型见040。|
|MESSAGE-025|建群与输入规则|`test_conversations.py:158` `test_create_group_ui_members_and_space`|UI 创建专用群、成员和对应空间。|
|MESSAGE-026|群信息与群面板|`test_conversations.py:176` `test_group_name_announcement_and_panel`|群名称/公告与面板持久化；所有长度/格式边界未覆盖。 **2026-11-24全量：本轮“任务”tab定位超时，实际为“定时任务”，后续断言未执行。**|
|MESSAGE-027|邀请模式|`test_conversations.py:187` `test_invite_mode_member_permission_contract`|邀请模式与普通成员的接口权限；完整 UI 加人流程未覆盖。|
|MESSAGE-028|成员加入、移除、退群和重入|`test_conversations.py:197` `test_member_leave_rejoin_history_and_owner_cannot_leave`|成员退出、重新加入及历史，群主不可直接退出；历史开关组合未覆盖。|
|MESSAGE-029|群主、管理员、成员权限|`test_conversations.py:207` `test_owner_admin_member_permissions_contract`|群主/管理员/普通成员权限接口；全部 UI 权限矩阵未覆盖。|
|MESSAGE-030|转让群主|`test_conversations.py:220` `test_transfer_owner_ui_and_restore`|UI 转让群主并恢复原群主。 **2026-11-25补充：转让后使用新群主账号验证管理入口；新群主认证API增删测试成员及授予/撤销管理员，旧群主被拒绝，最终恢复原群主。增删按钮点击未逐一执行。**|
|MESSAGE-031|解散群与关联空间|`test_conversations.py:233` `test_disband_denies_history_and_recycles_space`|解散群后拒绝访问历史及空间回收。|
|MESSAGE-032|项目群联动|`test_workflows.py:162` `test_project_member_sync_and_project_group_chat`|API 创建项目/加成员，UI 双端项目群对话及退出/解散入口限制；项目环境矩阵未覆盖。|
|MESSAGE-033|群 AI 回复模式与 Leader|`test_workflows.py:184` `test_group_ai_reply_modes_leader_and_member_permissions`|UI 切换回复模式/主Agent、刷新持久化、实际回复及成员越权接口；新增 test_agent_strategy.py：1/2个Agent × all/mentions/auto × 无提及/指定AI/@所有人共18种组合；真实触发及完成回复；未@的mentions分支采用12秒无回复/活动轮次观察，再在同群@指定Agent验证真实回复，复查原消息无回复。 **2026-11-24全量：本轮Leader入口需适配；双Agent all模式只收到一名回复而失败；未@的两个mentions分支缺决策终结证据而阻塞。** **2026-11-25全量：18个组合中specific-all-two-agents仅@一名却两名回复，确认缺陷并提交任务54（开发中/邓祥柏），其余17组合通过。**|
|MESSAGE-034|AI 新话题与上下文|`test_agent.py:11` `test_ai_new_topic_is_persisted_and_history_preserved`|新话题系统消息持久化、历史保留；跨话题记忆隔离未覆盖。|
|MESSAGE-035|AI 排队、停止与取消|`test_agent.py:155` `test_busy_queue_edit_delete_stop_and_send`|真实忙碌响应、排队编辑/删除、停止并发送及最终回复；全部多条排队排列未覆盖。|
|MESSAGE-036|引用选择、草稿与消息展示|`test_agent.py:23` `test_folder_reference_insert_remove_and_draft`|UI 文件夹引用添加/移除和刷新草稿保留。|
|MESSAGE-037|AI 真正读取引用与附件|`test_agent.py:34` `test_agent_reads_actual_folder_marker_not_prompt`|真实非空文件，Agent 返回仅文件内存在的标记和事实。|
|MESSAGE-038|会话技能|`test_agent.py` `test_conversation_skill_assembly_persist_new_topic_remove`|从消息 AI 同事创建专用助手；对话 + → 技能装配、刷新及新话题保留、移除，再以 API 读回持久化；2026-12-07 入口迁移定向通过。|
|MESSAGE-039|AI 会话状态、执行记录与自动化任务|`test_agent.py` `test_agent_reply_trigger_and_deleted_agent_cannot_send`；`test_workflows.py` `test_automation_task_create_edit_disable_delete`|真实回复、触发消息与执行记录关联；删除专用 Agent 后前端阻断；消息 → 自动化 → 创建周计划、搜索详情、编辑、禁用、刷新、取消当前待执行实例与删除。失败停用本轮计划并保留复现记录；成功清理。|
|MESSAGE-040|简易模式与办公应用端到端|`test_simple_mode.py:47` `test_simple_mode_agent_opens_office_file_and_reopens`|已有非空 DXF/DOCX/PPTX 样例 → 简易模式请求当前用户的超级 Agent 打开指定应用 → 实际 iframe/Canvas → 文件夹重开 → 源字节核对。Canvas 无可访问的源文件内容接口，界面加载不能证明文件正确解析；内容核验记 BLOCKED，保留截图人工复核。Agent自行创作保存办公文件分支尚未实现。 **2026-11-24全量：本轮CAD/Word/PPT三个节点均在首次打开超时；当前创建自定义AI同事，Agent回复只有超级助手能打开工作台应用，需适配测试身份；重开未执行。** **2026-11-25补充：新增同账号同DXF的安装/直接打开/自建/超级助手对照，安装正常而自建无法打开，前台能力清单存在身份差异；用户已确认属于产品设定，原能力对等预期不适用，不记缺陷；脚本已改为超级 Agent 的 CAD 打开回归；另验证超级助手派发指定自建助手，独立完成turn核验通过。只验证一名当前账号拥有的助手与简单计算，不代表任意助手权限或前台能力透传。**|
|MESSAGE-041|通知中心与业务跳转|`test_workflows.py:78` `test_mention_notification_click_targets_owned_conversation`|真实 @ 通知，点击跳转到正确会话。|
|MESSAGE-042|任务与多维表格联动|`test_workflows.py:34` `test_task_list_create_assign_priority_comment_complete`|UI 任务清单、新任务、负责人/优先级、评论、完成及刷新；多维表格独立全功能未覆盖。|
|MESSAGE-043|待办与 AI 工具执行|`test_agent.py:82` `test_agent_creates_real_personal_todo_and_delete`|Agent 实际创建个人待办、核对并删除。|
|MESSAGE-044|动态与消息分享|`test_integrations.py:12` `test_share_text_to_private_dynamic_like_comment_delete`|消息分享为私密动态、另一账号隔离、点赞/评论/删除。|
|MESSAGE-045|会议入口与纪要联动|`test_workflows.py:130` `test_meeting_invite_listener_transcript_end_and_minutes`|UI 会议邀请、旁听、结束、纪要；确定性转写素材由主持人 API 提交，未覆盖麦克风/ASR准确率。结束后的会议历史记录允许留存，活动会议必须结束。 **2026-11-24全量：本轮业务断言通过，但会议21结束后的历史记录缺少支持的删除契约，teardown失败，整体计失败。**|
|MESSAGE-046|设置、快捷键与外观|`test_conversations.py:242` `test_settings_usage_periods_and_shortcuts`|设置/快捷键 UI 入口；用量 24h/7d 仅接口校验（新版设置已移除用量标签）；主题/全部快捷键未覆盖。|
|MESSAGE-047|添加到便签与便签应用|`test_workflows.py:99` `test_copy_message_to_sticky_note_open_and_reopen`|消息添加到便签、编辑及重开，实际记录核验。|
|MESSAGE-048|会话鉴权、隔离与错误契约|`test_conversations.py:253` `test_nonmember_and_invalid_input_contracts`|非成员、非法输入真实错误契约；跨租户/超管矩阵未覆盖。|
|MESSAGE-054|Agent 读取非空文件夹生成 HTML 报告|`test_agent.py` `test_agent_reads_nonempty_folder_saves_and_reopens_html_report`|超级助手读取非空双文件，按复杂看板提示词汇总并生成 HTML，核对实际文件、有效 HTML 内容及源数据。按用户最新约定，实际生成有效 HTML 文件即通过；消息预览、Canvas 样式与交互不作为当前自动化通过门槛。早期50319与链接不可点击记录见历史验收报告。|
|MESSAGE-049|授权、发现群与绑定|[手工验证](../manual/message-external-groups.md)|2026-11-26 按用户要求移出自动化收集和发布门禁；需要外部平台授权后手工验证。|
|MESSAGE-050|双向文本与真实发送身份|[手工验证](../manual/message-external-groups.md)|2026-11-26 按用户要求移出自动化收集和发布门禁；需要外部平台授权后手工验证。|
|MESSAGE-051|外部媒体、提及、引用与撤回|[手工验证](../manual/message-external-groups.md)|2026-11-26 按用户要求移出自动化收集和发布门禁；需要外部平台授权后手工验证。|
|MESSAGE-052|发送异常与生命周期|[手工验证](../manual/message-external-groups.md)|2026-11-26 按用户要求移出自动化收集和发布门禁；需要外部平台授权后手工验证。|
|MESSAGE-053|外部资源归属与敏感字段|[手工验证](../manual/message-external-groups.md)|2026-11-26 按用户要求移出自动化收集和发布门禁；需要外部平台授权后手工验证。|

## 数据和结果处理

- 每项创建唯一 QAM 前缀资源，只清理账本中本项拥有的数据。成功后清理；失败保留复现业务数据和脱敏证据，尝试停止活动任务/会议。审计允许平台留存。
- 清理失败单独进入 cleanup.json 和发布门禁。2026-11-24 按用户确认：系统管理的群聊会话空间、单聊后台空间和 Agent 空间不支持用户删除，其存在不作为清理失败；明确排除直接 DELETE/purge，清理专用群聊使用 keep_space=true。仅普通测试文件夹、已登记文件等可删除业务资源要求清理；已结束的会议历史记录按用户确认允许留存，不计清理异常；活动会议仍须结束。
- 应用安装属于已授权的账号测试前置配置；不会在每项结束时卸载。
- 运行目录不可复用；历史结果保留。报告不保存登录密码、Cookie、Token、storageState、HAR 或 trace。

## 执行

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --headed
```

单独执行文件夹读取并生成 HTML 报告：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --headed --case-id MESSAGE-054
```

正式环境每轮必须由用户明确指定目标，再使用 `--stage post_release --target-url <本轮明确选择的正式环境>`；本次没有执行正式环境。

## 最新结论

2026-11-24已重新执行统一全量批次 `MESSAGE-UNIFIED-20261124`：90节点、54功能组，69通过、12失败、9阻塞、0未执行，发布门禁未通过。终端70个call通过中会议节点teardown失败，最终按69通过统计。已提交task50/51关联的3个节点仍失败。通过只覆盖实际断言，保留上述分支限制；历史合并统计不作为本轮结果。详见 [最新验收](message-latest-acceptance.md)、[问题与阻塞记录](message-unified-findings-20261124.md) 和 [统一执行流程](message-unified-execution.md)。


2026-11-24追加规则：明确 @ 一名 Agent 只要求该 Agent 回复，旧全量 specific-all-two-agents 的失败属于旧预期错误。群聊筛选改按当前搜索分组区域核验；Leader、定时任务入口已适配。历史全量数据保留；调整后定向实跑结果见 message-ui-rules-20261124.md。

最新定向实跑补充：MESSAGE-006、026、045及MESSAGE-033的Leader设置/清除通过；033策略矩阵18个组合最新均通过。MESSAGE-004已有关注先取消再关注、双端关系与已装应用核验通过，最后恢复原关注。通讯录/游客超管/动态/任务入口及AI同事详情页入口通过。MESSAGE-054已增强为消息内交互HTML报告验收，最新Agent返回50319失败，预览交互未执行。31个不同节点最新结果30通过/1失败/0阻塞；见[HTML报告复测](message-html-interactive-20261124.md)、[补充5节点复测](message-mentions-follow-20261124.md)。上表“全量”描述为此前原始批次，不代表目前仍有相同失败。

2026-11-25 五项补充结论以 [补充验证记录](message-followup-20261125.md) 为准，历史统计保留，不与本次定向结果混算。
