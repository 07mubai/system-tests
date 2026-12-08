# 2026-12-07 消息入口迁移：待确认观察

环境：os-beta.zleap.com，pre_release。仅本地记录，未提交新缺陷。

## 简易模式工作台遮挡文件引用弹层（2026-12-08复测已修复）

- 位置：消息 → 用户超级助手 → 简易模式 → +（文件、任务 / 技能）→ 文件和文件夹。
- 数据：创建本轮非空文件夹，搜索到对应文件夹，点击行末“引用”。
- 预期：引用按钮可点击，插入后可继续发送给超级助手。
- 实际：桌面投影的任务队列组件盖住弹层，Playwright 正常点击持续被 task-widget__hero / task-widget__task-name 拦截。尚未发送办公文件打开指令。
- 复现：全量及 RETEST1 的 CAD、Word、PPT 三节点均在引用阶段失败。取消本轮遗留待执行实例后，既有失败任务卡片仍遮挡；未操作账号既有任务。
- 证据：[RETEST1 CAD 截图](../runs/MESSAGE-MIGRATION-20261207-RETEST1/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_/ui-0-app-0.png)、同目录 ui-0-desktop.txt；全量/RETEST1 results.json 保存拦截日志。
- 测试脚本后续采用页面“收起工作台 → 引用文件夹 → 展开工作台”，恢复后再发送指令，继续验证办公文件打开、重新打开和源文件字节。没有使用强制点击或修改产品 DOM。
- 上述为2026-12-07历史现象。用户于12-08通知已修复，直接展开引用回归实跑通过，临时绕行已移除；[最新回归及证据](message-reference-fix-20261208.md)。

## 脚本适配问题（不作为已确认产品缺陷）

1. 消息与文件夹/CAD/会议窗口切换：先通过 Dock 显式激活消息，再操作导航。
2. 通讯录分类合并：当前群聊统一入口；AI 同事下展开我创建的/其他同事。
3. 游客保留企业成员分类入口：依据当前目录模型，验证不可展开部门及成员数据隔离。
4. 自动化编辑弹窗：点击编辑后等待 dialog 或 drawer 可见，取消 count() 即时分支。

## 失败适配任务保留

早期 AUTO1/AUTO3/AUTO4 任务 5998、5999、6001 已按本轮账本核对归属、禁用计划并取消活动实例，原记录保留，补记 retained-task-stop.json。RETEST1 的任务 6017 已由新 cleanup 在失败时自动禁用并取消实例 12188，清理问题为空。ENTRY2 创建超时实际生效的 Agent 2403 已补账本并保留。
