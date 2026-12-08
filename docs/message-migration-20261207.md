# 消息 App 入口迁移与全量回归（2026-12-07）

## 环境与结论

- 环境：os-beta.zleap.com；pre_release；pytest + Python Playwright Chromium。使用本地目标环境映射的测试账号。部署版本号未确认，不把本地源码版本视为线上版本。
- 范围：消息模块当前 49 个功能组、88 个测试节点。外部群授权 MESSAGE-049～053 仍为手工范围。
- 一次全量、两次定向复测后，按节点最后一次实跑合并：**85 通过、0 失败、3 阻塞、0 普通跳过、0 未执行**。**不是修正后再次全量**。门禁 blocked，尚未完整验收通过。
- 新版消息内 AI 同事创建、技能装配，以及消息 → 自动化的计划生命周期均通过。

## 各批次原始统计

|批次|节点|通过|失败|阻塞|耗时|
|---|---:|---:|---:|---:|---|
|MESSAGE-FULL-20261207-MIGRATION|88|81|7|0|52分14秒|
|MESSAGE-MIGRATION-20261207-RETEST1|8|4|4|0|5分10秒|
|MESSAGE-MIGRATION-20261207-RETEST2|4|1|0|3|4分10秒|

三批均 run_complete=true、cleanup_issues=[]，原始报告与失败数据保留。RETEST2 的 pytest 终端显示 3 skipped，统一结果均按 [BLOCKED] 记为阻塞。

## 脚本调整

1. [support/message.py](../support/message.py)：消息导航按当前 ARIA tab 定位；AI 同事从消息 → AI 同事 → 新助手 → 自定义助手 → 形象选择 → 选好了，下一步 → 名字/工作定位 → 创建助手 → 发消息。关键操作等待 30 秒。创建提交超时只按本轮唯一名称查询补账本，不重复创建。
2. [tests/message/conftest.py](../tests/message/conftest.py)：登录不再预检无关的文件夹窗口，公共动作超时 30 秒，减少动态效果。
3. [tests/message/test_workflows.py](../tests/message/test_workflows.py)：新增 MESSAGE-039 自动化任务生命周期，覆盖创建周计划、目标/可读空间、超级助手、搜索详情、编辑、禁用、刷新持久化、取消当前实例、删除及接口读回。编辑弹窗使用条件等待，避免挂载前 count() 分支误判。保留 MESSAGE-042 消息 → 任务清单的创建、指派、评论、完成链路。
4. [tests/message/test_contacts.py](../tests/message/test_contacts.py)：当前群聊统一入口；AI 同事下展开我创建的/其他同事。
5. [tests/message/test_extended.py](../tests/message/test_extended.py)：按新版目录模型验证游客保留企业成员入口、不能展开部门、看不到成员，接口仍须拒绝或返回空数据。该变化有本地 directory-model.test.ts 对应设计测试依据。
6. [tests/message/test_capability_followup.py](../tests/message/test_capability_followup.py) 与会议用例：CAD/文件夹/会议窗口切换后先从 Dock 激活消息，再操作导航。
7. [tests/message/test_simple_mode.py](../tests/message/test_simple_mode.py)：简易模式插入文件夹引用时，使用收起工作台 → 引用 → 展开工作台，再发送给超级助手；保留正常点击、打开、重开、源字节及内容断言。引用弹层遮挡单独记录，不声称已修复。
8. 清理：本轮登记周期任务在成功/失败时均禁用计划、取消活动实例并读回确认；成功清理，失败保留复现记录。修改文件已通过 py_compile，新增路径已真实运行。

## 原始失败定位及复测

|节点|原始全量失败阶段|适配后最新结果|
|---|---|---|
|MESSAGE-002 通讯录入口|旧项目群聊/其他群聊入口已合并|通过|
|MESSAGE-002 游客目录|旧断言要求隐藏企业成员分类，与新版模型不符|接口和 UI 数据隔离通过|
|MESSAGE-040 CAD 超级助手对照|文件夹前台窗口挡住消息导航，尚未执行 Agent 对照|切回消息后通过|
|MESSAGE-040 简易 CAD/Word/PPT 三节点|投影桌面任务组件挡住引用按钮，尚未发送指令|收起/恢复工作台后实际打开、重开、源字节均完成；Canvas 内容自动断言不足，3 阻塞|
|MESSAGE-045 会议纪要|会议结束后前台会议窗口挡住消息导航|切回消息后纪要断言通过|

额外复测的自动化生命周期在 RETEST1 暴露编辑弹窗挂载竞态；修正等待后 RETEST2 通过。

## 本轮主要通过链路

- AI 同事创建、会话、新话题和历史；+ → 技能装配、刷新、新话题保留与移除。
- 实际读取文件夹独立标记、待办创建删除；MESSAGE-054 实际生成有效 HTML 文件，按用户当前验收约定通过。HTML 可点击预览与复杂交互不作为本轮通过声明。
- MESSAGE-033 全部 19 个策略相关节点；超级助手安排指定自建助手执行。
- 通讯录普通/超管/游客、跨组织与游客好友、资料卡单聊、关注恢复和应用卡片。
- 实时发送/编辑/撤回、多端 read、角色授权事件、离线恢复、编辑持久化、引用草稿、历史滚动、回复、提及、转发、回应、附件及图片。
- 群聊创建、公告、成员、群主转让后权限与解散；任务清单、通知、便签、会议及项目群。
- 新版自动化计划完整生命周期。

## 剩余阻塞与观察

1. **MESSAGE-040 三类办公文件**：Canvas 加载与重开完成，源字节保持一致，但没有可访问的正文接口供脚本断言。保留两阶段截图，不以应用外壳加载代替内容验收。截图视觉检查：CAD 可见独立标记和图形，Word 可见中文及独立标记；PPT 可见独立标记，但中文显示方框且编辑器提示字体未安装。这些仅为截图观察，不将自动化阻塞改为通过，也不据此推断根因或提交新缺陷。
2. **简易模式引用弹层遮挡**：工作台展开时，任务组件覆盖引用按钮；改变准备步骤后办公链路得以继续，但直接展开状态的引用操作仍待确认。[现象与证据](message-migration-20261207-observations.md)。
3. 已提交缺陷保持真实断言，相关通过只表示本轮对应断言通过；未自动关闭工单。本轮没有新建缺陷任务。

## 数据保留与清理

- 成功夹具按账本清理；失败、阻塞及首次失败复现数据保留，不因复测通过而清除早期失败证据。
- 早期 AUTO1/AUTO3/AUTO4 任务 5998、5999、6001 已停用并取消活动实例，保留记录并补 retained-task-stop.json；RETEST1 任务 6017 已自动停用并取消实例 12188，验证新失败清理分支。
- ENTRY2 提交超时后实际创建的 Agent 2403 已找回并补账本，保留原数据。
- 群聊/单聊/Agent 空间由平台管理，不直接删除；会议已结束，历史及审计按约定留存；登录会话撤销并验证。

## 报告入口

- [88节点原始全量](../runs/MESSAGE-FULL-20261207-MIGRATION/report.html)
- [8节点第一次定向复测](../runs/MESSAGE-MIGRATION-20261207-RETEST1/report.html)
- [4节点第二次定向复测](../runs/MESSAGE-MIGRATION-20261207-RETEST2/report.html)
- [按节点最新结果合并](../runs/MESSAGE-MIGRATION-CONSOLIDATED-20261207/REPORT.md) · [合并JSON](../runs/MESSAGE-MIGRATION-CONSOLIDATED-20261207/latest-results.json)

## VS Code 执行

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --target-url https://os-beta.zleap.com/
```

需要显示浏览器时加 --headed。账号继续从本地环境映射配置读取。
