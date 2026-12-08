# 消息 App 全量排查与脚本适配（2026-11-30）

环境：`https://os-beta.zleap.com/`；阶段：`pre_release`；Python pytest + Playwright Chromium。

## 执行结果

|批次|范围|通过|失败|阻塞/跳过|未执行|
|---|---|---:|---:|---:|---:|
|[全量 MESSAGE-20261130-171326](../runs/MESSAGE-20261130-171326/report.md)|87 节点|52|35|0|0|
|[适配后定向复测 MESSAGE-20261130-181056](../runs/MESSAGE-20261130-181056/report.md)|MESSAGE-002/015/035，共 8 节点|6|2|0|0|

按每个节点最后一次实际执行合并，87 节点当前为 **55 通过、32 失败**，发布门禁失败。这是两个批次的合并状态，不是适配后再次执行全量。[合并 JSON](../runs/MESSAGE-CONSOLIDATED-20261130/latest-results.json)保留每个节点的来源批次。两次运行都正常完成，未出现共享浏览器断开。

## 脚本修改及验证

|位置|修改原因与最终行为|验证|
|---|---|---|
|`tests/message/test_contacts.py`，`contacts()`|当前页面的「AI 同事」位于消息主导航；直接使用该导航，其他通讯录栏目仍按各自入口检查。|MESSAGE-002 的通讯录、游客视野、超管视野共 3 节点通过。|
|`support/message.py`，`MessageAPI.one()`|发送成功后读列表存在延迟；改为最长 10 秒条件轮询，保留正文及服务端 message_id 匹配。检测到重复仍立即失败。|MESSAGE-015 的普通成员 @、全体成员 @ 均通过；全过滤空态也通过。|
|`tests/message/test_agent.py`，排队用例|等待忙碌控件时检查当前消息对应的 Agent 终态；Agent 快速失败导致控件消失时，记录真实执行错误，避免仅报找不到按钮。通过「排队」按钮执行排队动作。|MESSAGE-035 明确报 Agent `50319`；未到达后续排队编辑/删除/停止并发送的完整验收。|

修改文件已通过 Python 语法编译检查。已提交缺陷关联仍保留，按真实断言执行，没有强制失败或改成跳过。

## 当前仍失败的场景

|功能|当前失败节点数|观察结果与边界|
|---|---:|---|
|MESSAGE-015 AI 提及候选及回复|1|候选/发送之后 Agent 返回 `50319`，整条链路失败。普通成员 @、全体成员 @、全过滤空态已复测通过。|
|MESSAGE-033 多 Agent 回复策略|19|执行证据含 Agent `50319`，未完成策略验收；无法据此证明历史「仅 @ 一名但两名回复」缺陷是否修复。|
|MESSAGE-034 新话题、MESSAGE-035 排队、MESSAGE-037 读取源文件、MESSAGE-039 回复触发、MESSAGE-043 待办、MESSAGE-045 会议材料处理|6|各 1 个节点失败，Agent 返回 `50319`，未获得相应预期业务结果。|
|MESSAGE-040 办公应用与超级助手派发|5|CAD/Word/PPT 3 节点直接报 `50319`；另外 2 条 CAD 打开与派发节点报下游结果未出现，其执行数据同样含 `50319`。直接 CAD 打开对照已执行，不应仅凭本轮失败归因为未安装 CAD，或独立认定派发能力缺陷。|
|MESSAGE-054 HTML 报告|1|源文件夹中已准备 2 个非空文件；观测到 Agent `50319` 前未发现目标 HTML 保存成功，无生成成功证据，判失败。验收仍为生成并保存非空有效 HTML 即通过，不要求交互预览。|

合计 32 个失败节点。`50319` 是当前 Agent 返回的实际错误码，以上只能定位到执行失败阶段；本轮未证明其服务端根因，不能将其解释成统一的浏览器或定位器错误。

历史缺陷回归中，MESSAGE-013/017 接收方正文实时同步、MESSAGE-036 引用草稿持久化本轮断言通过；保留原任务关联，未关闭或修改已有工单。

## 证据与数据清理

- [全量逐项问题](../runs/MESSAGE-20261130-171326/issues.md)与[全量 HTML 报告](../runs/MESSAGE-20261130-171326/report.html)。
- [定向复测逐项问题](../runs/MESSAGE-20261130-181056/issues.md)与[复测 HTML 报告](../runs/MESSAGE-20261130-181056/report.html)。
- 全量清理账本有 52 条 `deleted_and_purged`、35 条 `retained_for_regression`、12 条 `revoked_and_verified`；定向复测分别为 6、2、8 条。这些是清理记录数，不是独立资源数量。
- 两批 `cleanup_issues` 均为空。通过用例数据按既有规则清理，失败用例数据与证据保留；此前失败但本轮复测通过的旧批次数据未自动清除。
- 会话空间、系统 Agent 空间不执行删除；会议历史及审计按用户约定留存。没有重新加入外部平台群聊授权用例，没有提交新缺陷任务。

## VS Code 全量执行

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --target-url https://os-beta.zleap.com/
```

每次执行会产生新的运行目录，旧报告与失败复现数据保留。
