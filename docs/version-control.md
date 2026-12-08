# 版本管理与协作

## 仓库与目录

- GitHub：`07mubai/zleap-system-tests`，私有仓库。
- 当前电脑：`C:\python\pytest-auto-sys`。
- 主分支：`main`。
- 版本内容：pytest / Playwright 脚本、支持模块、配置模板、功能说明与执行文档。
- 本地保留：真实账号和 SSH 信息、登录状态、虚拟环境、运行报告、截图、失败复现数据及任务提交回执。

## 新电脑安装

```powershell
git clone https://github.com/07mubai/zleap-system-tests.git
cd zleap-system-tests
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
Copy-Item config/environment-accounts.example.json config/settings.local.json
```

按 [账号配置说明](environment-accounts.md) 为每个目标地址单独填写本地配置。测试环境模板默认引用本地 `系统测试账号.txt`；新电脑可以提供该文件，或将该环境改为 `accounts` 数组并填写普通成员、游客及必要的权限账号。不要把真实配置复制到示例文件。企业数量与账号角色需按实际环境配置。

## 执行

```powershell
.\.venv\Scripts\python.exe run_tests.py --module folder --stage pre_release --target-url https://os-beta.zleap.com/
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --target-url https://os-beta.zleap.com/
```

正式环境执行前，必须由用户指定本轮目标环境。成功数据清理；失败数据留作复现和回归。审计记录及会议历史允许留存。缺陷、阻塞及未执行项按实际结果记录。

## 日常提交与推送

在当前目录的 VS Code PowerShell 终端执行：

```powershell
git status --short
git diff
# 确认本次修改范围后，填写实际文件路径：
git add tests/message/test_simple_mode.py docs/message-reference-fix-20261208.md
git diff --cached --stat
git commit -m "fix(message): update reference regression"
git push origin main
```

`git commit` 保存本地版本，`git push` 上传到 GitHub。后续由 Codex 修改测试代码时，按用户要求在完成适当验证后提交并推送，同时报告提交号、变更和验证结果。用户明确要求暂不提交或推送时遵循当次指令。

多人或多电脑工作时，先确认工作区状态再更新：

```powershell
git status --short
git pull --ff-only origin main
```

有未提交改动或分叉时先检查差异，保留本地工作；不要强制推送或覆盖其他提交。测试环境变更不等于测试结果通过，未重跑的范围需明确记录。

## 版本里不存放的内容

`.gitignore` 排除账号、SSH 文件、`*.local.*` 配置、`.env`、浏览器认证状态、`runs/`、`outputs/`、`bugs/`、`task-sync/` 及压缩包。历史文档可以引用这些本地证据，仓库内没有对应证据时不能视为已完成复测。

提交前检查暂存差异，新增文件同样检查密码、Token、Cookie、真实手机号或邮箱。忽略规则不能替代内容检查。不要将生产环境自动测试设置为每次推送自动执行。


## 2026-12-08 首次入库检查

- Python 脚本语法检查：71 个文件通过；3 个配置 JSON 解析通过。
- 离线自检：账号隔离 16 项、执行生命周期 10 项、文件夹报告 5 项、消息报告 9 项，共 40 项通过。
- 消息报告离线测试夹具补齐 `enterprise_scope` 和 `ordinary_accounts`，对齐当前报告接口。
- 暂存文件已检查本地凭据匹配、常见 Token 和私钥格式；真实凭据及运行产物未入库。
- 原始功能手册保留本地，脱敏副本位于 `docs/app-logic/`。
- 首次入库未触发远程业务测试；历史通过与阻塞结论参见各模块执行记录。
