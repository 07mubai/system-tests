# 文件夹六项失败定位与复测（2026-12-15）

目标：`https://os-beta.zleap.com/`，`pre_release`，Chromium。
本轮只复测 FOLDER-015、027、028、029、030、031；不代表文件夹全模块或整体发版验收通过。
部署版本未确认。本地产品代码用于定位，不能视为服务器已部署版本。

## 原因与修改

| 用例 | 本轮定位 | 脚本调整 | 最新结果 |
|---|---|---|---|
| FOLDER-015 默认打开应用 | 原先要求 Gridcraft 提供 TXT 打开能力，但该应用未注册 TXT handler | 准备 Wordcraft，读取真实安装应用的 TXT handlers，选择不同于当前默认项的 handler；仍要求至少两个候选，验证持久化并恢复原设置 | 通过（B） |
| FOLDER-027 单文件同步并查看知识 | 后端任务成功；新版任务卡入口名称是“查看任务：任务名”，按钮没有旧脚本依赖的文本内容 | 通过可访问名称打开任务；状态和执行方式选择“全部”；验证任务与知识索引结果，点击“查看知识”打开真实知识窗口 | 通过（D） |
| FOLDER-028 文件夹递归同步 | 与单文件同步共用的任务卡定位不匹配 | 使用修正后的任务监控与详情入口 | 通过（D） |
| FOLDER-029 同步终态与错误追踪 | 与单文件同步共用的任务卡定位不匹配 | 使用修正后的任务监控；失败终态仍判失败 | 通过（D），本次观察为成功终态 |
| FOLDER-030 RSS 采集与产物 | RSS 创建表单、产出目录及卡片操作已变更 | 适配“新建「RSS」数据源”“订阅源地址”“检测并添加”；跟踪新版自动创建的产出子文件夹；等首次执行结束后手动执行，并核对新实例成功、实际文章及 UI 文件列表 | 通过（G） |
| FOLDER-031 RSS 启停与删除 | 新版用“暂停自动采集 / 恢复自动采集”直接按钮，旧脚本查找菜单启停项 | 适配新卡片操作；从启用状态验证暂停、恢复，独立读取配置状态，删除后确认页面和接口都不可读 | 通过（G） |

六项最初还遇到同一个前置变化：文件夹搜索框由“搜索空间内容”更名为“搜索文件内容”。已集中到 `FolderPage.search_box`，兼容两种名称，供 fixture、搜索用例及接收方入口使用。

新版 RSS 产出位置的“我的文件”对应超级 Agent 主空间，并在该父目录下自动新建与配置同名的普通文件夹；原账号主目录下的测试根不在可选项中。脚本验证新文件夹的名称及父目录，把新文件夹登记为本用例资源，不把超级 Agent 主空间登记为可删除资源。

RSS 使用本地提供的真实订阅源。前两个候选未返回可用预览，后续中国日报财经源可用；未使用模拟内容。成功采集两篇文章，核对标题、来源 URL、正文分隔及至少一段连续正文。显式手动执行读到了第二次实例 `run_seq=2` 且 `succeeded`；脚本排除执行前已有实例，避免误用首次执行结果。

知识链路验证任务成功、索引结果和“查看知识”窗口打开，沿用用户已确认的验收范围。未增加事项生成要求，也未声称验证了知识正文全部内容或人为制造失败节点。

## 执行记录

证据保存在本机 `runs/`，不提交仓库：

- A：`FOLDER-SIX-20261215-A`，六项在旧搜索框定位处发生 setup error。
- B：`FOLDER-SIX-20261215-B`，默认应用通过，其余五项暴露后续界面不匹配。
- C：`FOLDER-KNOWLEDGE-20261215-C`，单文件知识同步通过。
- D：`FOLDER-CHAINS-20261215-D`，三个知识链路通过；RSS 卡在旧输出目录选择。
- E：`FOLDER-RSS-20261215-E`，真实文章采集通过；启停卡在旧操作名称。
- F：`FOLDER-RSS-20261215-F`，RSS 两项通过，0 失败、0 阻塞。
- G：`FOLDER-RSS-20261215-G`，与 GitHub 已有的其他表单兼容逻辑合并后，RSS 两项再次通过。保留“新连接 / 已连接”标签及紧凑“保存”表单支持；本轮部署未显示该紧凑表单，未声称覆盖其执行结果。

最新按用例汇总：6 通过，0 失败，0 阻塞；这些结果来自上面的针对性复测，未重新执行整个 folder 模块。报告文件名采用本轮会话日期；原始日志保留执行主机及服务器时间，未改写时间戳。

成功用例的业务数据已删除并清空回收站，cleanup 记录无异常，测试会话已撤销。中间失败轮次的复现资料和资源按既定规则保留，相关 RSS 配置已停用。没有自动登记新缺陷。

已检查 F 轮截图 `rss-outputs.png`（两篇文件可见）和 `rss-resumed.png`（自动更新状态及暂停入口可见）。各轮 `results.json`、`report.html`、`cleanup.json`、`data.json` 保存判定和资源账本。

离线验证：Folder 报告自检 5 项通过，执行生命周期自检 13 项通过；本次提交的 6 个 Python 文件语法解析通过；`git diff --check` 通过。

## VS Code 执行

运行整个文件夹模块：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module folder --stage pre_release --target-url https://os-beta.zleap.com/
```

仅复测这六项：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/folder/test_folder_entries.py::test_default_open_app_persist_and_restore tests/folder/test_folder_knowledge.py tests/folder/test_folder_rss.py --browser chromium --module folder --stage pre_release --target-url https://os-beta.zleap.com/ --run-dir runs/folder-six-recheck --html runs/folder-six-recheck/report.html --self-contained-html -v
```

再次执行时请使用新的 run-dir，避免覆盖先前证据。
