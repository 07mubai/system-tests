# 消息 App 新版测试环境全量回归：2026-11-25

环境：`https://os-beta.zleap.com/`；阶段：`pre_release`；Python pytest + Playwright Chromium。当前记录仅涵盖消息 App 已实现的自动化范围。

## 执行结果

全量原始批次 `MESSAGE-FULL-RELEASE-20261125`：**92 节点，78 通过、9 失败、5 阻塞，0 未执行**。54 个功能组为 42 通过、7 失败、5 阻塞。发布门禁失败。

适配新版页面入口并定向补测后，同一节点取最后一次实跑结果：**92 节点，80 通过、4 失败、8 阻塞**；54 个功能组为 44 通过、4 失败、6 阻塞。发布门禁仍失败。**这是跨批次合并视图，不是一次新的全量执行**。所有原始报告及断言结果保留。

| 批次 | 通过 | 失败 | 阻塞 | 说明 |
| --- | ---: | ---: | ---: | --- |
| [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) | 78 | 9 | 5 | 完整执行全部 92 节点 |
| [MESSAGE-RELEASE-UI-RECHECK-20261125](../runs/MESSAGE-RELEASE-UI-RECHECK-20261125/report.html) | 0 | 9 | 0 | 第一轮新版 UI 适配补测 |
| [MESSAGE-RELEASE-UI-RECHECK2-20261125](../runs/MESSAGE-RELEASE-UI-RECHECK2-20261125/report.html) | 2 | 6 | 1 | 第二轮适配；技能装配通过 |
| [MESSAGE-RELEASE-UI-RECHECK3-20261125](../runs/MESSAGE-RELEASE-UI-RECHECK3-20261125/report.html) | 2 | 3 | 3 | 超级 Agent 能力通过；办公 Canvas 内容验收阻塞 |
| [MESSAGE-RELEASE-AGENT-RECHECK4-20261125](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/report.html) | 1 | 2 | 0 | 实际读取文件通过；引用和 HTML 链路仍失败 |

[最新节点合并 JSON](../runs/MESSAGE-RELEASE-CONSOLIDATED-20261125/latest-results.json) · [原始全量报告](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) · [原始全量结果](../runs/MESSAGE-FULL-RELEASE-20261125/results.json)

## 既有缺陷的回归结论

| 用例 / 任务 | 本轮结果 | 结论和范围 |
| --- | --- | --- |
| MESSAGE-033 / 任务54 | 通过 | 历史失败的 `specific-all-two-agents` 本轮通过；18 个矩阵组合及额外提及回复分支共19节点通过。仅说明本轮未复现，未修改或关闭工单。 |
| MESSAGE-013、017 / 任务51 | 失败 | 发送方编辑普通成员聊天消息后，接收方15秒内未实时显示新正文。历史工单所述“切换会话后刷新”作为既有复现说明保留；本轮失败断言为接收方当前会话正文未更新。 |
| MESSAGE-036 / 任务50 | 失败 | 新版入口已成功插入文件夹引用；刷新后草稿里的移除引用按钮消失，引用未保留。 |
| MESSAGE-054 / 任务53 | 失败 | 补查原消息，报告文件名呈普通段落文本，30秒内未出现匹配链接或预览按钮；未进入样式/交互验收。与历史不可点击预览现象一致；本轮没有定位内部根因。 |
| MESSAGE-054 / 任务55 | 本轮未观察到50319 | 本轮 HTML 真实存在，但未保存到指定源文件夹；消息中无可点击入口。不能据此认定历史50319已彻底修复，也不能计完整链路通过。 |

## 四个失败节点

| 用例 | 当前失败点 | 最近实跑批次 |
| --- | --- | --- |
| MESSAGE-036 | 刷新后文件夹引用丢失 | [MESSAGE-RELEASE-AGENT-RECHECK4-20261125](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/tests_message_test_agent.py__test_folder_reference_insert_remove_and_draft_chromium_/data.json) |
| MESSAGE-054 | 420秒内未在指定源文件夹找到报告；补查消息也无可点击预览入口 | [MESSAGE-RELEASE-AGENT-RECHECK4-20261125](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/data.json) |
| MESSAGE-013 | 接收方编辑正文未实时同步 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/tests_message_test_conversations.py__test_realtime_send_edit_recall_without_reload_chromium_/data.json) |
| MESSAGE-017 | 编辑保存后接收方正文未实时同步 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/tests_message_test_conversations.py__test_edit_cancel_save_and_persist_chromium_/data.json) |

## HTML 报告的独立核验

测试源文件夹 `QAM05488a428f13`（16101）包含两份非空文件：项目说明.md（3847）与验收明细.txt（3848）。Agent 回复中的项目、数量、负责人和批次标记与真实源文件一致。MESSAGE-037 的独立标记读取用例也已通过。

报告 `QAM05488a428f13-report.html`（3851）经接口实际读取成功：MIME 为 text/html，25,314 字节，位于当前会话空间16103；该空间另有同名产物3849。指定源文件夹16101仍只有两个源文件。源码存在批次标记、CSS、JavaScript、筛选和主题控件；源码检查不等于浏览器交互通过。

原会话2817显示文件名，但没有可点击报告链接/按钮，样式、筛选、排序、主题和明细交互均未执行到。Agent 声称源文件夹只读，此为其回复，尚未独立验证权限原因。前台能力按用户确认的产品设定使用超级 Agent；此文件读取/生成用例使用可处理文件的独立 Agent，其失败未归因为自建 Agent 前台能力差异。

[补查接口证据](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/preview-diagnostic/final-result.json) · [消息页面截图](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/preview-diagnostic/chat-preview-final.png) · [回读的 HTML 源码](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/preview-diagnostic/report-source.html)

## 八个阻塞节点

| 范围 | 节点数 | 已执行部分 | 阻塞原因 |
| --- | ---: | --- | --- |
| MESSAGE-040：CAD、Word、PPT | 3 | 超级 Agent 在简易模式打开真实文件，关闭后经文件夹重新打开，源文件字节一致 | Canvas 已加载，但无可访问的正文核验接口；当前脚本保守保留 blocked，需截图人工验收或增加内容观测能力。 |
| MESSAGE-049～053：外部平台群链路 | 5 | 前置条件检查 | 缺少获授权的专用飞书/钉钉/企微群及绑定资源。 |

截图观察：CAD 图形和样例标记可见；Word 中文正文和样例标记可见；PPT 英文标记与数字可见，中文显示方框。PPT 同时出现字体缺失提示，尚未确认原因，不以此替代内容断言。

- [cadcraft 重新打开截图](../runs/MESSAGE-RELEASE-UI-RECHECK3-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_/cadcraft-file-reopen.png)
- [wordcraft 重新打开截图](../runs/MESSAGE-RELEASE-UI-RECHECK3-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_/wordcraft-file-reopen.png)
- [deckcraft 重新打开截图](../runs/MESSAGE-RELEASE-UI-RECHECK3-20261125/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_/deckcraft-file-reopen.png)

## 已通过的重点链路

通讯录游客/超管视野、跨企业及游客好友分支、双方“我的朋友”、应用分享卡片、资料卡单聊、同账号多端已读、角色实时事件、AI候选与过滤、多级回复、撤回、250条历史滚动、多Agent回复矩阵、新群主增删成员及授权/撤销均在本轮相应断言中通过。超级 Agent 打开 CAD 能力、超级 Agent 安排自建助手执行并核验独立子回合通过。技能装配用例包含接口装配和持久化核验，不能代表未实现的所有 UI 装配分支均覆盖。

## 清理与复现数据

通过的测试资源按原策略删除并清空回收站；失败/阻塞的用例资源保留回归。以下为清理台账的资源记录数，含登录会话，不能当作用例数量相加。

| 批次 | 删除并清空 | 登录会话撤销并核验 | 留存回归 | 清理异常 |
| --- | ---: | ---: | ---: | ---: |
| [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/cleanup.json) | 78 | 12 | 9 | 0 |
| [MESSAGE-RELEASE-UI-RECHECK-20261125](../runs/MESSAGE-RELEASE-UI-RECHECK-20261125/cleanup.json) | 0 | 4 | 9 | 0 |
| [MESSAGE-RELEASE-UI-RECHECK2-20261125](../runs/MESSAGE-RELEASE-UI-RECHECK2-20261125/cleanup.json) | 2 | 4 | 7 | 0 |
| [MESSAGE-RELEASE-UI-RECHECK3-20261125](../runs/MESSAGE-RELEASE-UI-RECHECK3-20261125/cleanup.json) | 2 | 4 | 6 | 0 |
| [MESSAGE-RELEASE-AGENT-RECHECK4-20261125](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/cleanup.json) | 1 | 4 | 2 | 0 |

独立补查未新增业务数据，仅读取保留会话及文件，所建登录会话已撤销。用户超级 Agent 原历史、审计、平台管理会话空间、已结束会议历史按约定留存。本轮未新增或关闭工单。

## 脚本调整和校验

适配“文件、任务 / 技能”和新的文件引用选择器；引用控件限定聊天正文，避免同名控件干扰。超级 Agent 新话题准备等待历史加载，并处理已有空话题状态。HTML 目标保存超时会采集真实回复及任务状态，仍保持失败断言。

实跑验证见各批次；补充执行 Python 编译及消息报告规则校验9项通过。最后追加的超时证据采集只做编译检查，未再触发完整Agent生成回合。

## 全部功能组最新结果

这里只统计已实现节点；更细分的覆盖缺口仍见 [覆盖范围](message-automation-coverage.md)。

| 功能组 | 最新状态 | 节点数 | 最近结果来源 |
| --- | --- | ---: | --- |
| MESSAGE-001 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-002 | 通过 | 3 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-003 | 通过 | 3 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-004 | 通过 | 2 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-005 | 通过 | 2 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-006 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-007 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-008 | 通过 | 2 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-009 | 通过 | 2 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-010 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-011 | 通过 | 2 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-012 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-013 | 失败 | 2 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-014 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-015 | 通过 | 4 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-016 | 通过 | 2 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-017 | 失败 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-018 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-019 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-020 | 通过 | 2 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-021 | 通过 | 2 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-022 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-023 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-024 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-025 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-026 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-027 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-028 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-029 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-030 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-031 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-032 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-033 | 通过 | 19 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-034 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-035 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-036 | 失败 | 1 | [MESSAGE-RELEASE-AGENT-RECHECK4-20261125](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/report.html) |
| MESSAGE-037 | 通过 | 1 | [MESSAGE-RELEASE-AGENT-RECHECK4-20261125](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/report.html) |
| MESSAGE-038 | 通过 | 1 | [MESSAGE-RELEASE-UI-RECHECK2-20261125](../runs/MESSAGE-RELEASE-UI-RECHECK2-20261125/report.html) |
| MESSAGE-039 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-040 | 阻塞 | 5 | [MESSAGE-RELEASE-UI-RECHECK3-20261125](../runs/MESSAGE-RELEASE-UI-RECHECK3-20261125/report.html) |
| MESSAGE-041 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-042 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-043 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-044 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-045 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-046 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-047 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-048 | 通过 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-049 | 阻塞 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-050 | 阻塞 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-051 | 阻塞 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-052 | 阻塞 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-053 | 阻塞 | 1 | [MESSAGE-FULL-RELEASE-20261125](../runs/MESSAGE-FULL-RELEASE-20261125/report.html) |
| MESSAGE-054 | 失败 | 1 | [MESSAGE-RELEASE-AGENT-RECHECK4-20261125](../runs/MESSAGE-RELEASE-AGENT-RECHECK4-20261125/report.html) |
