# 2026-11-23 Playwright 断连与运行中断排查

用户日志包含 `APIRequestContext.fetch was never awaited` 和父进程等待 pytest 时的 `KeyboardInterrupt`。后者说明运行收到了中断，不能仅凭该堆栈确认浏览器关闭的起因。项目使用同步 Playwright API，本次未发现将异步 API 当作同步 API 调用的代码。

## 已有证据

`runs/FOLDER-20261123-114858` 为一次完整文件夹运行：前4项通过，第5项的 setup 报浏览器上下文已经关闭，清理处的 context.close 异常覆盖了更早错误。之后连续出现 APIRequestContext 已关闭、Playwright connection closed。该轮的36条失败不能全部视为各自独立的产品缺陷；连接失效后的用例没有完成相应业务验证。确切的断连诱因（窗口关闭、驱动异常或外部中断）现有证据不足。

## 已实施处理

- 检出共享浏览器或共享请求/驱动断连时设置 pytest 的停止状态，不再执行后续用例。单个页面关闭但共享浏览器健康时仍保留正常的用例失败，不将普通超时、断言失败自动归入基础设施问题。
- 报告补充 `execution_status`、`execution_stop_reason`、`run_complete`。触发断连的执行项标为 blocked / infrastructure，后续未执行用例保持 not_executed，门禁不通过。pytest终端仍会显示触发停止的原始异常，便于排查。
- 请求上下文确认关闭后禁止继续创建 fetch 请求；上下文清理只容忍已关闭错误，其余错误继续上报。
- 清理时连接已不可用则保留登记ID，标记 cleanup_pending；没有调用阶段结果的中断用例保留数据。中断清理不算成功，连接中断时不能保证完成远程停用/注销。
- 入口脚本捕获 Ctrl+C，给共享控制台中的 pytest 子进程最多20秒收尾，再按需终止，返回非零并记录 interruption.json。硬终止或强制关闭终端时仍可能无法生成完整报告。
- 没有修改 site-packages，没有添加屏蔽 RuntimeWarning 的配置，也没有修改产品功能断言。

## 验证

1. `scripts/check_execution_lifecycle.py`：10项离线检查通过，覆盖断连分类、停止钩子、请求防重入、清理登记、Ctrl+C等待和超时终止分支。
2. `runs/LIFECYCLE-disconnect-20261123`：本地合成测试主动关闭自己的 Chromium，第一项触发基础设施停止，第二项未执行，退出码2，未出现未等待协程警告。此目录属于本地故障注入验证，没有登录平台，不是文件夹业务验收。
3. `runs/FOLDER-027-lifecycle-20261123`：测试环境 headed 执行1通过、123未选择，11.61秒。按照用户新口径完成单文件同步→任务管理器→计算节点任务成功→查看知识。业务数据 deleted_and_purged，两条测试会话 revoked_and_verified，未出现协程警告。

此次未重跑完整文件夹模块，也未将本次单用例通过解释为全量通过。历史失败数据及原始报告未改写。

## 重跑

在项目目录的 VS Code PowerShell 中：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module folder --stage pre_release --headed --case-id FOLDER-027
```

完整文件夹模块去掉 `--case-id FOLDER-027`。正常运行等待终端输出最终报告；需要中断时按一次 Ctrl+C，等待收尾提示。测试环境执行默认使用本地配置中的专用账号。
