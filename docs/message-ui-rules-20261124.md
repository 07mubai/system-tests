# 消息 App 页面入口与规则调整复测

后续更新：用户明确提及回复必须 @、已有关注允许取消再关注后，新增5节点复测全部通过。当前31节点最新汇总为30通过/1阻塞，详见[补充复测](message-mentions-follow-20261124.md)。本文以下保留本批次当时结果。

日期：2026-11-24。环境：`https://os-beta.zleap.com/`；阶段：`pre_release`；Python pytest + Playwright Chromium。

用户确认 MESSAGE-033 的明确 @ 行为属于正常情况，页面入口需要适配，会议历史允许留存。本轮已修改脚本并定向实跑。31个不同测试节点按各自最后一次实跑结果汇总：**27通过、4阻塞、0仍失败**。这是跨定向批次的节点对照，不是新的90节点全量结果，不据此宣称发布门禁通过。

## 规则与脚本

- MESSAGE-033：明确 @ 一名 Agent，仅该 Agent 回复，优先于群聊默认回复模式；@所有人核验全部 Agent；无 @ 时遵循 all/mentions/auto 与 Leader 设置。18个策略组合中16通过、2阻塞；原 specific-all-two-agents 失败属于旧测试预期错误，本轮已实跑通过。
- MESSAGE-006：群聊/全部筛选 tab 已移除。用搜索会话、群聊结果 region、实际会话 ID 和消息摘要完成验收，已通过。
- 消息主导航统一从“消息导航”区域按入口可见名称定位，覆盖消息、通讯录、动态、任务。游客/超管视野、通讯录、好友申请、动态分享/点赞/评论/删除、任务创建/指派/完成与刷新持久化已复测通过。
- MESSAGE-026：群面板按当前“成员、定时任务、群公告、群设置”入口操作，已通过；Leader 和清除 Leader 用当前按钮名称，并校验更新响应与真实保存结果。
- AI 同事应用有时直接打开详情页。脚本等待实际页面入口，在列表折叠时点击“展开 AI 同事列表”，再创建专用测试 Agent；单聊创建/复用/删除契约补跑通过。
- MESSAGE-045：活动会议仍须结束并确认 ended，会议历史记为 `meeting_history_retained / allowed_retained`，不调用历史删除、不将留存计为清理失败。会议邀请、旁听、确定性转写素材、结束、纪要和 teardown 均通过。实际会议22历史已留存；本测试不覆盖真实麦克风/ASR准确率。
- MESSAGE-054：预览出现“设备性能可能不足”时点击“仍然继续”，随后继续校验应用和真实产物。已完成源文件读取、HTML生成保存、事实/计算核验、Wordcraft打开及关闭重开；Canvas正文人工核验仍阻塞。

主要修改：`support/message.py`、`tests/message/test_agent_strategy.py`、`test_conversations.py`、`test_contacts.py`、`test_extended.py`、`test_integrations.py`、`test_workflows.py`、`test_simple_mode.py`。

## 原始批次

|批次|节点|通过|失败|阻塞|说明|
|---|---:|---:|---:|---:|---|
|[MESSAGE-UI-RULES-20261124](../runs/MESSAGE-UI-RULES-20261124/report.md)|23|19|1|3|失败为旧“清除主 Agent”按钮，补跑修正|
|[MESSAGE-LEADER-ENTRY-20261124](../runs/MESSAGE-LEADER-ENTRY-20261124/report.md)|1|1|0|0|清除 Leader、实际回复、成员权限补跑通过|
|[MESSAGE-NAV-ENTRY-20261124](../runs/MESSAGE-NAV-ENTRY-20261124/report.md)|8|6|1|1|失败为 AI 同事详情页创建入口前置定位，补跑修正|
|[MESSAGE-AI-ENTRY-20261124](../runs/MESSAGE-AI-ENTRY-20261124/report.md)|1|1|0|0|AI 同事入口及专用单聊补跑通过|

原始批次共33次节点执行；同一节点只取最后一次实跑结果得到31节点的27通过/4阻塞。两次修复前失败保留原始证据，不改写历史。各批次 cleanup.json 均无 issues。单函数补跑的完整功能组覆盖不足会使该批次门禁继续 blocked，不能把节点通过等同于发布通过。

## 未解除的阻塞

|功能|阻塞原因|处理方式|
|---|---|---|
|MESSAGE-033 ×2|mentions 模式无 @ 时，12秒内无回复且无活动轮次；缺少权威唤醒决策终结证据|保留现场，补可核验的服务端决策证据后复测，不能仅靠短时无回复判通过|
|MESSAGE-054|Canvas 不暴露可访问正文，自动化无法证明实际渲染正文正确|源HTML已核验，保留两次预览截图供人工核验|
|MESSAGE-004|账号之间已有关注关系|保留既有关系；后续提供无关注关系的专用账号再验证关注/取关闭环|

HTML证据：[首次打开截图](../runs/MESSAGE-UI-RULES-20261124/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/wordcraft-html-open-1.png)、[重开截图](../runs/MESSAGE-UI-RULES-20261124/tests_message_test_agent.py__test_agent_reads_nonempty_folder_saves_and_reopens_html_report_chromium_/wordcraft-html-open-2.png)。

[节点最新结果对照JSON](message-ui-rules-latest-20261124.json)仅用于追溯本轮定向复测，不替代原始 results.json。

测试数据政策：通过后定向清理；失败/阻塞保留复现数据，活动任务停止、会议结束；审计、平台管理的会话空间、已结束会议历史允许留存。此次未自动新建工单。

最终收集仍为90节点（`MESSAGE-UI-FINAL-COLLECT-20261124`，仅收集，未执行）。本轮未重跑其余59节点；历史全量仍为 `MESSAGE-UNIFIED-20261124` 的69通过/12失败/9阻塞，已提交task50/task51未在这轮回归，不能据此判断修复。
