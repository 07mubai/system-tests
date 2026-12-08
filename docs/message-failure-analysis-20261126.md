# 消息模块失败排查与范围调整（2026-11-26）

环境：https://os-beta.zleap.com/，pre_release。

## 结论

用户提供的失败列表对应原全量运行 [MESSAGE-20261125-200955](../runs/MESSAGE-20261125-200955/report.md)：92 个测试节点，78 passed、6 failed、8 blocked。本次检查原始证据并对两个未关联缺陷的功能定向复测，没有再次执行整套消息测试，不把定向结果改写成新的全量统计。

6 条失败中，4 条与已提交的 3 个缺陷现象吻合；1 条为脚本时序问题，已修正并通过复测；1 条为资料卡应用浮层未出现，最终脚本复测通过，首次失败的完整原因仍未确定。本次未创建新缺陷、未关闭已有任务。

## 逐项排查

|功能/原失败节点|原始失败原因与证据|既有缺陷关联|本次处理|
|---|---|---|---|
|MESSAGE-036 `test_folder_reference_insert_remove_and_draft`|刷新后正文草稿中的文件夹引用丢失，找不到“移除引用”按钮。|[任务 50](../task-sync/20261124-MESSAGE-036/README.md)|与已提交现象吻合，保留失败断言。此次未重跑该节点。|
|MESSAGE-054 `test_agent_reads_nonempty_folder_saves_and_reopens_html_report`|源文件读取、HTML 生成和保存已完成；消息中找不到可操作的报告预览入口。|[任务 53](../task-sync/20261124-MESSAGE-054/README.md)|与已提交的 HTML 无法点击预览吻合。此次未重跑该节点。|
|MESSAGE-004 `test_profile_follow_both_directions_and_installed_app_list`|关注/取消关注已完成；接口有已安装应用，悬停后断言未找到应用列表浮层。即时页面快照中仅有外层资料卡，没有应用列表。|现有消息缺陷登记中无对应项。|提前读取核对数据、明确定位外层资料卡及嵌套应用浮层，增加应用数量/名称和空态断言，失败时即时留证。最终复测通过；没有用重试吞掉失败，尚不能断言已定位首次失败的唯一根因。|
|MESSAGE-013 `test_realtime_send_edit_recall_without_reload`|发送方编辑后，接收方当前聊天正文没有实时显示编辑结果。|[任务 51](../task-sync/20261124-MESSAGE-017/README.md)|与已提交现象吻合；任务已注明用户实测“需要切换下会话就会刷新”。此次未重跑该节点。|
|MESSAGE-017 `test_edit_cancel_save_and_persist`|编辑保存后，接收方正文仍保留旧内容。|同一[任务 51](../task-sync/20261124-MESSAGE-017/README.md)|与 MESSAGE-013 合并登记，无须重复提交。此次未重跑该节点。|
|MESSAGE-031 `test_disband_denies_history_and_recycles_space`|点击确认解散后立刻请求历史接口，尚未等待异步解散成功响应，可能读到解散前状态。|没有对应已提交缺陷。|增加等待 POST disband 的响应并校验成功，然后核验接收方历史权限、会话列表移除及回收站空间。最终复测通过；解散 code=0，历史访问被拒绝 code=40400。|

### HTML 报告的失败阶段

原运行中的 `generated-report.html` 为 18,873 字节，保存文件 production=3866；Agent 消息 576351 的时间线 completed，未返回 send_error，实际文件内容核验已执行。该次失败发生在消息中的预览入口，不应计为历史[任务 55 的 50319](../task-sync/20261125-MESSAGE-054/README.md)再次复现。

Agent 回复中的链接指向 `zleap://file/3867`，与核验的保存文件 3866 不同，这是后续排查线索，尚不能据此断言根因。预览入口阻塞后，报告内部点击交互未执行。

## 外部群聊移出自动化

已删除 `tests/message/test_external.py` 中 MESSAGE-049～053 的 5 个授权阻塞占位节点，范围见[外部群手工验证](../manual/message-external-groups.md)。不调整后续用例编号，也不修改历史报告。

当前收集为 **49 个功能组、87 个测试节点**；这 5 项不再参与自动化门禁。原有另外 3 条 Office Canvas 人工核验阻塞仍保留：仅加载办公应用外壳无法证明源文件及正文正确，不能直接计为通过。

## 本次验证

|运行|内容|结果|
|---|---|---|
|[MESSAGE-SCOPE-CHECK-20261126](../runs/MESSAGE-SCOPE-CHECK-20261126/report.md)|只收集当前消息自动化清单|87 节点；门禁 not_evaluated，非实跑通过。|
|[MESSAGE-FAILURE-RECHECK-20261126](../runs/MESSAGE-FAILURE-RECHECK-20261126/report.md)|资料卡、分享卡片、群解散首轮排查|2 passed、1 failed；资料卡浮层未出现。|
|[MESSAGE-INSTALLED-APPS-PROBE-20261126](../runs/MESSAGE-INSTALLED-APPS-PROBE-20261126/report.md)|资料卡悬停诊断和分享卡片|2 passed；资料卡首次悬停即通过，未触发诊断重试。诊断重试随后从代码移除。|
|[MESSAGE-FINAL-RECHECK-20261126](../runs/MESSAGE-FINAL-RECHECK-20261126/report.md)|最终脚本：资料卡应用列表、应用分享卡片、群聊解散|**3 passed，84 deselected，40.45 秒**；仅代表这 3 个节点通过。|

报告规则校验 `scripts/check_message_reporting.py` 的 9 项检查通过。通过数据按既有流程清理；原失败运行的复现数据及证据保留。

## VS Code 执行

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --target-url https://os-beta.zleap.com/
```

该命令会直接收集调整后的消息范围，外部群的 5 条不会再出现授权阻塞。
