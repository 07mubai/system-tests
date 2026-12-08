# 提及回复与关注链路复测

日期：2026-11-24。环境：`https://os-beta.zleap.com/`，`pre_release`。工具：Python pytest + Playwright Chromium。

本次按用户补充的规则调整并实跑5个测试节点：**5通过、0失败、0阻塞**，执行83.68秒。属于定向复测，没有执行新的90节点全量。

## 验收规则与实现

- MESSAGE-033：提及回复（mentions）模式必须 @ Agent 才回复。单Agent和双Agent各验证未 @ 场景：12秒内没有关联Agent回复或活动轮次；随后在同群 @ 指定Agent，验证真实完成回复并回答23，再次查询原消息仍无Agent回复。该否定分支采用有限观察窗口加真实响应对照，不再因缺服务端唤醒决策终结证据判为阻塞。
- MESSAGE-033：指定 @ 的单Agent及双Agent原有分支一并回归，只允许被 @ 的Agent完成回复。
- MESSAGE-004：已有关注关系时，允许先取消再关注。通过资料卡UI执行变更，核验发起方关注列表与接收方粉丝列表、我的关注和对方已装应用列表，再取消关注；finally恢复最初关系并核验。失败也尝试恢复，过程写入data.json。

涉及代码：`tests/message/test_agent_strategy.py`、`tests/message/test_contacts.py`。执行流程与范围文档已同步。

## 实际结果

|节点|结果|
|---|---|
|MESSAGE-033：1个Agent，提及回复，未 @，再 @ 进行响应对照|通过|
|MESSAGE-033：2个Agent，提及回复，未 @，再 @ 指定一个进行响应对照|通过|
|MESSAGE-033：1个Agent，提及回复，指定 @|通过|
|MESSAGE-033：2个Agent，提及回复，指定 @ 一个|通过|
|MESSAGE-004：关注、取消关注、双端关系与资料卡应用|通过|

本次MESSAGE-004初始为已关注，实际完成“取消→关注→取消→恢复关注”；`follow_baseline_restored`为true。5个节点的message_cleanup均无issues，cleanup.json无异常，成功数据按流程清理。审计、已结束会议历史及平台管理空间留存规则继续执行；本轮未创建会议。

[原始HTML报告](../runs/MESSAGE-MENTIONS-FOLLOW-20261124/report.html) · [原始逐项结果](../runs/MESSAGE-MENTIONS-FOLLOW-20261124/results.json) · [清理记录](../runs/MESSAGE-MENTIONS-FOLLOW-20261124/cleanup.json)

该批次原始报告只执行两个功能组内的部分节点，另14个节点为not_executed，故release_gate仍为blocked；不能把5个定向节点通过等同于全量门禁通过。

## 更新后的定向验收

合并此前定向批次，并按每个节点最后一次真实执行结果取值，仍为31个不同节点：**30通过、1阻塞、0仍失败**。MESSAGE-033的18个策略组合最新均通过；MESSAGE-004原关注关系阻塞解除。原始批次及历史全量不倒改。

唯一剩余阻塞为MESSAGE-054：源HTML事实与计算、生成保存、Wordcraft打开和重开已完成，Canvas正文需人工核验截图。证据见[此前报告](message-ui-rules-20261124.md)。

[31节点最新结果对照](message-ui-rules-latest-20261124.json) · [最新验收](message-latest-acceptance.md)。此前已提交task50/task51本轮未复测，不据此判定修复；没有新提交bug。
