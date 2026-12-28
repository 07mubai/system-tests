# 按目标地址配置测试账号

已经支持按 `--target-url` 精确选择账号。同一环境切换模块只改 `--module`；切换发版阶段还要改 `--stage`。填写账号不需要发到聊天里，也不需要 SSH 信息。

## 你需要填写的文件

打开仓库的 `config/settings.local.json`，按 URL 添加或更新对应配置栏：

| 目标地址 | stage | 当前账号来源 |
| --- | --- | --- |
| https://os-dev.zleap.com/ | pre_release（默认） | 该 URL 配置的 `.6` 专用 `credentials_file` 或 `accounts` |
| https://os-beta.zleap.com/ | pre_release（须显式指定） | 保留原 os-beta 账号配置 |
| https://beta.zexrtq.com/ | post_release | 该地址下面的 `accounts`，填写空白的 contact、password |
| https://os.zleap.com/ | post_release | 该地址下面的 `accounts`，填写空白的 contact、password |

两个正式环境分别填写，即使使用相同账号，也在各自地址下明确配置。JSON 使用英文双引号，最后一个元素后不加逗号。密码中的反斜杠写成 `\\`，双引号写成 `\"`。文件已被 `.gitignore` 忽略。

已提供不含账号的参考模板 `config/environment-accounts.example.json`。实际修改本机 `settings.local.json`，不要用示例文件覆盖已填好的本地文件。

每个正式环境的 `accounts` 提供 member-a、member-b、guest 三种账号栏，按该环境已有账号填写：

```json
{
  "alias": "member-a",
  "role": "本企业部门成员A",
  "contact": "填写该环境绑定的手机号或邮箱",
  "password": "填写该账号密码"
}
```

`contact` 是登录标识，支持绑定手机号、邮箱或系统支持的登录名。验证码发送用例使用独立的 `verification_contacts`（见下节），不复用账号密码。`alias` 是脚本内部代号，`role` 用于选择角色，不会修改服务器上的实际权限。`user_id`、个人空间 ID 无需填写，运行时从登录接口读取。

| alias | 填写的真实角色 | 用途 |
| --- | --- | --- |
| member-a | 本企业普通部门成员 A | 主操作账号、文件所有者、消息发送方 |
| member-b | 同一企业普通部门成员 B | 接收方、共享权限、双端实时同步 |
| guest | 未绑定企业和部门的游客账号 | 游客视野、好友分支 |

两名普通成员用于接收方、共享权限、消息实时同步等链路；仅有 member-a 时仍可运行文件操作、Agent 对话等单账号场景。游客与超管分别用于对应角色场景，不能替代第二名普通成员。账号彼此独立，保证测试登录后实际具有相应身份。全空的 contact/password 行视为未配置；只填其中一项会报配置错误。缺少角色不会被计为通过，按对应前置条件报告。

普通账号按数组顺序选择，角色名称需要包含 `部门成员` 或 `游客`。如需明确指定普通账号顺序，可在相同地址配置下添加：

```json
"folder_account_aliases": ["member-a", "member-b"]
```

此列表只引用已经填写的普通成员；SaaS 当前只有一个成员时填写 `["member-a"]`，或直接省略该字段。

## 当前正式环境的执行范围

根据 2026-11-26 确认，`beta.zexrtq.com` 与 SaaS `os.zleap.com` 均只有一家企业，两个 URL 配置均设置：

```json
"enterprise_scope": "single"
```

- MESSAGE-003 的跨企业好友分支不适用，从执行清单排除，报告保留排除原因，不计通过或阻塞。同企业好友与游客分支保留。
- MESSAGE-002 超管视野只验证现有企业和部门的可见性，不再要求必须出现两家企业；仍需单独提供超管账号。
- SaaS 当前仅一个普通成员：单账号场景照常执行；需要第二个成员的群聊、收发、已读、关注、共享等组合场景提前记为 `[BLOCKED]`，不会因数组越界或缺少账号产生初始化 ERROR。
- 缺少游客或超管时，仅其角色场景记录阻塞。超管和游客不作为普通成员补位。

`enterprise_scope` 按 URL 隔离。测试环境保持原多企业范围；以后正式环境增加第二家企业，再把对应配置改为 `multiple` 并补齐跨企业账号。增加同企业成员只需填写 member-b；下次收集自动解除双成员前置条件阻塞。当前一个成员配置不代表完整消息或文件夹模块通过门禁。

`--check-config` 会显示企业范围及普通成员/游客数量；`--collect-only` 可离线生成消息或文件夹模块 `test-plan.md` 和 `test-plan.json`，查看不适用分支和账号阻塞清单，不登录目标环境。

## 文件夹模块的账号条件

两个正式地址均按单企业范围处理。文件夹当前自动化用例无需两家企业；同企业的共享、权限和所有权移交仍需两个独立普通成员。

- 单成员可执行：导航、创建/上传、文档编辑、复制移动、搜索标签、个人回收站、默认打开应用、最近使用/项目入口、知识库同步、RSS。应用、知识库及计算节点条件仍在实际执行时验证。
- 双成员分支：FOLDER-020 六种权限组合、FOLDER-022 继承/黑名单/撤权、FOLDER-023 共享删除回收站、FOLDER-024 移交、FOLDER-025 与我共享入口。账号不足时在初始化前记为 `[BLOCKED]`。
- FOLDER-025 已拆为“最近使用及项目入口”和“接收方与我共享”两个执行项，单成员可执行前一个；功能组只有全部所选分支通过才能通过。
- FOLDER-021 继续排除自动化，FOLDER-026 继续手工校验。

只查看对应环境计划：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module folder --stage post_release --target-url https://os.zleap.com/ --collect-only
```

## 超管账号

需要覆盖超管视野及权限清理时，在对应地址配置中添加与 `accounts` 同级的字段：

```json
"permission_cleanup_account": {
  "alias": "permissions-admin",
  "role": "超级管理员",
  "contact": "填写该环境超管登录标识",
  "password": "填写超管密码"
}
```

常规文件和消息操作仍选普通成员，超管只用于要求该角色的检查和必要权限清理。超管配置也按地址隔离。

## 验证码发送测试联系方式

在本地 `config/settings.local.json` 的目标 URL 配置下添加 `verification_contacts`，与账号密码分开配置。顶层的旧配置只在没有 URL 配置的原 os-beta 兼容模式下读取：

```json
{
  "verification_contacts": {
    "phone": "填写用于接收短信验证码的手机号",
    "email": "填写用于接收邮箱验证码的地址"
  }
}
```

同一联系方式服务端限制 60 秒内只允许发送 1 次；验证码发送用例每个联系方式每轮只发一次，未配置的联系方式记为 blocked。手机号走真实短信通道，邮箱走 SMTP 通道。

验证码登录用例发送后需要读取投递的验证码。接口在 mock/开发通道返回 dev_code 时直接使用；真实通道不返回 dev_code 时，可在同一目标 URL 配置下补充可选取码来源：

```json
{
  "verification_code_sources": {
    "phone": { "mode": "dev_code" },
    "email": {
      "mode": "imap",
      "host": "填写 IMAP 服务器地址",
      "port": 993,
      "username": "填写邮箱账号",
      "password": "填写邮箱授权码",
      "mailbox": "INBOX",
      "timeout_seconds": 120
    }
  }
}
```

真实短信通道没有可读来源，手机号验证码登录在现网通道上记为 blocked；邮箱未配置 IMAP 时同样记为 blocked。密码与授权码只保存在本地忽略文件，不写入报告。

## 只检查配置

以下命令只读取本地配置并显示目标地址、阶段、账号数量和角色数量，不登录、不启动浏览器、不创建远程测试数据：

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module message --stage post_release --target-url https://beta.zexrtq.com/ --check-config
```

没有填写该地址账号时返回 CONFIG_ERROR；填写后应显示非零 CONFIGURED_ACCOUNTS。配置检查不能判断密码是否正确、实际角色是否匹配以及应用或计算节点是否可用，这些由真实测试校验。

## 执行命令

测试环境：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module message --stage pre_release --target-url https://os-dev.zleap.com/
```

正式环境一，必须在本轮明确选定地址：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module message --stage post_release --target-url https://beta.zexrtq.com/
```

正式环境二：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module message --stage post_release --target-url https://os.zleap.com/
```

文件夹改 `--module folder`，登录模块改 `--module auth`；显示浏览器加 `--headed`。不带 `--target-url` 时只有 pre_release 使用默认测试地址，正式环境每轮必须显式指定。

## 扩展其他地址和兼容旧文件

要新增环境，在 `environment_profiles` 中增加一个以完整站点根地址为键的对象，指定 `stage` 和该环境 `accounts`。已知地址的阶段不能互换；已知正式地址不能作为 pre_release 使用。地址匹配忽略根地址末尾斜杠、主机名大小写及 HTTP(S) 默认端口，不接受路径、查询参数或内嵌账号密码。

也可以给某地址配置独立 `credentials_file`，使用原 `系统测试账号.txt` 的手机号表格和统一密码格式；不要将多个环境账号混在同一份旧格式文本中。显式 URL 配置优先，`ZLEAP_CREDENTIALS_FILE` 仅影响没有 URL 配置的原 os-beta 兼容模式，不影响 `.6`。原顶层 accounts、超管、别名和文本文件配置不再自动用于其他地址。

切换环境前，目标环境本身需要具备用例要求的应用、超级助手、计算节点、知识库等条件。此次改动和离线检查未在正式环境执行任何业务测试。
