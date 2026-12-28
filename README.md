# Zleap 系统自动化测试

使用 Python + pytest + Playwright，当前实现密码登录、验证码发送、会话、文件夹 APP、消息 APP、系统设置和用户反馈 App 自动化测试。2026-12-16 起随登录页改版恢复验证码发送用例（手机号与邮箱各发一次，使用本地配置的专用联系方式）；2026-12-17 起补充验证码登录用例（AUTH-013～018），通过接口返回的 dev_code 或本地配置的 IMAP 邮箱读取验证码，不通过 SSH 或日志取码。

## 运行

默认目标是 `.6` 测试环境 https://os-dev.zleap.com/，Chromium 无头执行：

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py
```

新机器先执行 `py -m venv .venv`、`.\.venv\Scripts\python.exe -m pip install -r requirements.txt` 和 `.\.venv\Scripts\python.exe -m playwright install chromium`。运行入口会先验证 Chromium 启动；如浏览器文件缺失，使用同一 Python 环境自动安装 Chromium 后重试。其他启动异常会提前停止，输出一次 BROWSER_SETUP_ERROR，并在运行目录写入 preflight.json，不再将环境故障重复报告成 21 条用例错误。可用 `--run-name` 设置唯一报告目录；重复目录会被拒绝，避免覆盖历史证据。`--case-id AUTH-001` 可重复传入以筛选当前有效用例。已排除编号会报错。

发版前执行测试环境；发版后每次先由用户选择正式环境，再使用 `--stage post_release --target-url <本轮用户选择的正式环境地址>`。允许的正式环境是 https://beta.zexrtq.com/ 和 https://os.zleap.com/。正式环境账号单独配置，不自动复用测试环境账号。

## 账号配置

按目标地址分别填写本地 `config/settings.local.json` 的 `environment_profiles`。为 `.6` 的 URL 配置 `credentials_file`（该环境专用账号表）或 `accounts`；原 os-beta 测试环境可显式选用，保留独立账号。两个正式环境各自在对应 URL 下填写 `accounts` 的 contact、password。账号和超管配置按地址隔离，不自动复用其他环境账号。本地配置和原账号文件均在忽略列表中。

填写示例、普通成员/游客/超管角色及执行命令见 [按环境配置账号](docs/environment-accounts.md)。参考空模板为 `config/environment-accounts.example.json`。`alias` 使用内部代号，`role` 用于角色选择，实际身份由登录返回核验。

先只检查配置，不登录、不操作远程数据：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module message --stage post_release --target-url https://beta.zexrtq.com/ --check-config
```

普通密码登录标识可填手机号或邮箱。验证码发送与验证码登录用例读取本地 `config/settings.local.json` 中目标 URL 的 `verification_contacts`（phone/email），未配置时记为 blocked。验证码登录还需要能读取验证码：`verification_code_sources` 可按 phone/email 配置 `{"mode": "dev_code"}` 或 `{"mode": "imap", "host", "port", "username", "password", "mailbox"}`；真实短信通道无法读取验证码时手机号验证码登录记为 blocked。正式环境运行同时指定 `--stage post_release` 和本轮选择的 `--target-url`；同一地址切换模块只需改 `--module`。

## 当前范围

保留 AUTH-001～024 全部 24 个范围编号；登录模块按当前账号配置展开为 31 个场景：密码登录 12 个、验证码发送 4 个、验证码登录 6 个、会话 9 个。其中 5 个带 fault_injection 标记，浏览器局部模拟用于验证错误处理；相关真实服务端检查在报告中说明。

验证码登录（AUTH-013～018）覆盖手机号/邮箱验证码登录、错误验证码、空码与未发送验证码、连续 5 次输错锁定、60 秒重发与验证码一次性使用。取不到验证码时用例记为 blocked，不计通过。历史编号保持稳定，历史报告不改写。

- `tests/auth/test_password_login.py`：密码成功、手机号加密码、空字段、错误密码、不存在账号、空白处理、显隐、Enter、防重。
- `tests/auth/test_code_send.py`：登录方式切换与凭证隔离、手机号发码、邮箱发码与 60 秒重发限流、联系方式格式校验。
- `tests/auth/test_code_login.py`：手机号/邮箱验证码登录、错误验证码、空码与未发送验证码、5 次输错锁定、重发覆盖与一次性使用。
- `tests/auth/test_login_session.py`：刷新页面、新标签页、退出和撤销、匿名保护、账号切换、令牌轮换、刷新恢复、密码请求异常恢复。
- `pages/login_page.py`：密码登录、文件夹打开及退出操作。
- `support/`：配置、接口核验、密码请求节流、会话账本、清理及当前范围。
- `docs/login-test-scope-v1.md`：当前用例范围；`docs/latest-acceptance.md`：最新实际结果。

## 报告与门禁

`runs/<运行ID>/` 下生成 report.html、report.md、results.json、events.json 和 cleanup.json。范围报告明确标注 excluded 用例；缺前置条件为 blocked，不计通过。失败截图遮挡输入、账号栏和业务内容。报告不包含密码、Cookie、Token，认证 trace/HAR/video/storageState 关闭。

使用 run_tests.py 执行门禁：0 表示所选范围通过，3 表示前置条件不足或其他阻塞，pytest 失败码表示执行失败。部分编号通过只代表所选范围；登录模块全套通过也仅代表当前密码登录和会话模块，不代表整个系统发版通过。其他 APP 的业务链路后续继续补充。

每条测试结束撤销并核验独立测试会话；登录模块不创建业务文件或账号，不删除已有专用账号，审计记录允许留存。真实缺陷保留脱敏证据，后续业务模块发现缺陷时保留对应复现对象与依赖，回归通过后清理。

验证边界：未覆盖真实时间自然到期的 access token（浏览器 401 注入触发后执行真实刷新）、数据库级不存在账号未被创建、预置私有数据的跨租户行级隔离。AUTH-008 和 AUTH-024 的错误为浏览器局部模拟。环境服务和有效期配置未修改。


## 文件夹 APP

31个功能分组已实现为42个执行项，涵盖导航、文档创建编辑、导入、真实分片、复制移动、默认应用、标签、回收站、双账号权限、共享移交、知识库任务、RSS及本地目录选择能力检查。功能说明见 `docs/folder-test-scope-v1.md`，逐分支覆盖与限制见 `docs/folder-automation-coverage.md`，最新实测结果见 `docs/latest-folder-acceptance.md`。

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module folder
.\.venv\Scripts\python.exe run_tests.py --module folder --case-id FOLDER-004 --case-id FOLDER-027
```

建议始终使用项目内虚拟环境Python，避免系统pytest依赖不一致。可加 `--headed` 显示浏览器。每轮自动生成独立目录；指定 `--run-name` 时必须唯一。

文件夹用例使用真实UI与API，不注入知识库或RSS成功结果。知识库任务真实失败即failed，绝不xfail；群组/Agent身份不足和原生目录选择器无法操作为blocked。部分用例通过仅代表实际断言分支。当前FOLDER-023共享删除回收站语义与手册存在差异，保留失败待产品确认。

每条业务用例生成专用QA目录；data.json登记资源ID。成功数据仅按登记ID清理，失败数据保留回归，RSS失败配置先禁用。默认应用恢复到测试前设置。 FOLDER-015前置会安装缺失的Gridcraft和Wordcraft，已有安装直接复用，并核验真实TXT文件处理器；两应用保留为测试账号固定依赖。登录模块和文件夹模块的门禁分开，文件夹通过不能代表整个系统已发版通过。


消息 APP 模块（测试环境，显示浏览器）：

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --headed
```

单项可附加 --case-id MESSAGE-054；每次使用新的运行目录。覆盖边界见 docs/message-automation-coverage.md，实际结果见 docs/message-latest-acceptance.md。

## 系统设置 APP

8 条用例覆盖导航与角色可见性、系统配置四开关读写与成员 40300、通知应用开关、免打扰跨会话同步、快捷键改绑与恢复默认、默认应用改绑与还原、存储用量页与接口一致、纯色壁纸切换与还原。用例自带数据还原，失败截图自动脱敏。覆盖边界见 [系统设置自动化覆盖](docs/settings-automation-coverage.md)。

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module settings --stage pre_release --target-url https://os-dev.zleap.com/
.\.venv\Scripts\python.exe run_tests.py --module settings --case-id SETTINGS-002
```

需要系统管理员权限的用例（SETTINGS-001/002）使用账号文件中的超级管理员；壁纸、快捷键、默认应用、存储用量、通知使用普通成员或游客账号。

## Bug 提交

新 bug 的任务进度默认「开发中」；消息 App bug 默认负责人为邓祥柏。创建、查重、附件及回读核验步骤见 [Bug 提交执行流程](docs/task-cli-usage.md)。

## 消息 App 统一执行与问题台账

完整套件统一执行：`.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --headed`。实际节点数以本次收集结果为准；已提交 bug 保持真实失败断言，运行中持续记录问题和阻塞，结果与证据集中在本轮 runs 目录。详见 [消息 App 统一执行流程](docs/message-unified-execution.md)。


## GitHub 与版本管理

仓库：`07mubai/zleap-system-tests`（私有）。本地工程继续使用 `C:\python\pytest-auto-sys`。

新电脑克隆后，安装依赖、配置各环境专用账号，再执行测试。真实账号文件、`config/*.local.json`、虚拟环境、运行证据和历史任务回执均不上传。每轮执行产物留在本地 `runs/`，文档中的历史证据链接需要对应的本地运行目录。

安装、首次配置、提交与推送步骤见 [版本管理与协作](docs/version-control.md)。

## 用户反馈 App

在默认测试环境 `.6` 执行 `run_tests.py --module feedback`，覆盖提交回执、图片预览、编辑、处置、评论、撤回、企业隔离和 `r/w/x` 权限组合。详见[账号配置与用例索引](docs/feedback-automation.md)。
