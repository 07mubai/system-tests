# 最新验收结果

日期：2026-11-17。测试环境：https://os-beta.zleap.com/。

运行目录：[AUTH-20261117-175346](../runs/AUTH-20261117-175346/report.md)。使用用户原命令 `.\.venv\Scripts\python.exe run_tests.py` 重跑，执行耗时 207.79 秒。Chromium 启动预检查通过，未触发自动安装。

按用户要求移除验证码登录相关用例后，当前 14 个有效范围编号展开为 21 个参数化场景：21 通过，0 失败，0 阻塞，0 跳过。密码模块 12 个、会话模块 9 个。其中 5 个带浏览器局部故障注入标记，其余 16 个为真实链路或界面校验。当前密码登录与会话范围门禁为 passed，不代表整个系统的发版结论。

AUTH-009～018 已排除，另移除 AUTH-019 验证码会话及 AUTH-024 发送验证码异常分支。排除项不计通过或阻塞。本轮没有发送验证码，没有运行 SSH 取码。

清理或核验失效 15 个测试会话，0 个清理失败。清理明细：{"revoked_and_verified": 13, "already_revoked_or_rotated": 2}。本轮未创建业务账号、文件或其他业务对象；审计记录允许留存。

本轮 7 个文本证据文件的密码与 JWT 扫描通过，verification.json 保存核对结果。HTML、Markdown、JSON、事件和清理报告位于同一运行目录。源码摘要见 source-manifest.json。浏览器预检查的就绪、缺失后安装成功、安装失败、其他启动异常四种分支以 mock 验证通过。

覆盖边界：当前正向账号为手机号加密码；没有邮箱或管理员密码的正向样本。AUTH-023 浏览器 401 通过局部注入触发，刷新及令牌轮换调用真实服务；未验证自然时间到期、数据库级不存在账号未注册、预置私有数据的跨租户行级隔离。其他 APP 业务链路仍需后续补充。

历史运行 login-acceptance-20261117 的 47 次执行结果及短信日志探测保持原样，仅供历史追溯，不作为当前范围的门禁结果。


终端故障记录：AUTH-20261117-175108 的 21 项 setup error 原因为 Playwright 找不到 Chromium 可执行文件，业务测试未执行。修复运行入口，增加启动前检查和缺失时自动安装，再以原命令完整验证通过。该历史报告保留用于追溯，不作为产品缺陷。

此前 [password-session-20261117-no-code](../runs/password-session-20261117-no-code/report.md) 的完整回归与 [password-rejection-final-20261117-no-code](../runs/password-rejection-final-20261117-no-code/report.md) 的定向回归作为历史记录保留。
