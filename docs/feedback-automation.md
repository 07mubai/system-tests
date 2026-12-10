# 用户反馈 App 自动化

在仓库根目录执行。依赖安装和浏览器准备沿用仓库 README。

```powershell
$env:ZLEAP_CREDENTIALS_FILE = 'C:\test\系统测试账号.txt'
.\.venv\Scripts\python.exe run_tests.py --module feedback --collect-only
.\.venv\Scripts\python.exe run_tests.py --module feedback
.\.venv\Scripts\python.exe run_tests.py --module feedback --case-id FBK-010 --case-id FBK-011
```

如默认 Chromium 环境出现启动台或动画等待问题，可在命令后加 `--browser-channel chrome`，使用已安装的 Google Chrome。

旧版账号表也可放在仓库根目录，由默认配置读取。使用 URL 专属配置时，在 `config/settings.local.json` 的 os-beta 配置段填写 `accounts` 和 `feedback_account_aliases`。后者按下表将角色映射到 `accounts` 中的账号 `alias`。原测试账号表可按角色说明自动匹配。超管也可从该环境的 `permission_cleanup_account` 取得。

| 角色键 | 测试身份 |
|---|---|
| `super` | 超级管理员 |
| `enterprise` | 企业 A 管理员 |
| `enterprise2` | 企业 B 管理员 |
| `member`, `memberB` | 企业 A 两个普通成员 |
| `other`, `member2B` | 企业 B 两个普通成员 |

授权用例要求目标成员起初没有直接授权，并会撤销临时权限并读回。请使用专用账号串行执行，避免两个运行同时改动相同的测试成员授权。

| ID | 验收点 | 执行数 |
|---|---|---:|
| FBK-001 | 提交、回执、本人列表详情和服务端读回 | 1 |
| FBK-002 | 上传 PNG，提交人及企管可打开图片预览 | 1 |
| FBK-003 | 成员之间隔离，待处理时可编辑，开始处理后锁定 | 1 |
| FBK-004 | 企管保存状态、优先级、备注，提交人可见处理结果 | 1 |
| FBK-005 | 空白评论不可发送，提交人与企管双向评论，持久化作者和内容 | 1 |
| FBK-006 | 取消和确认撤回，详情与历史评论保留，操作入口锁定 | 1 |
| FBK-007 | 两企业反馈与候选成员隔离，超管跨企业可见并处置 | 1 |
| FBK-008 | 超管及企管添加、修改、撤销处置权限，刷新后核验 | 2 |
| FBK-009 | 新反馈保存后仍能读取同账号和其他账号的历史反馈 | 1 |
| FBK-010 | 对应原 TC-FBK-011。快速双击只发一次保存请求并落一条记录 | 1 |
| FBK-011 | 无授权及 `r/w/rw/x/rx/wx/rwx` 八种组合，验证 Tab、处理和白名单操作 | 8 |

用例的写操作通过实际页面发起，并通过页面和真实服务端读回。运行证据在 `runs/` 下的本轮目录。`report.md` 汇总结果，`results.json` 记录每条执行和门禁，`feedback-evidence.json` 记录本轮自建数据、断言及截图索引，`cleanup.json` 记录临时授权和测试会话清理。产品禁止删除反馈，自建 `QA-FBK-` 记录保留在测试环境。窄窗口裁切、非 PNG 附件和批量反馈容量不在本套验收范围内。
