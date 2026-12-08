# 2026-11-20 文件夹五条失败用例定位与定向复测

环境：https://os-beta.zleap.com/；pre_release；Python 3.12 + pytest + Playwright Chromium（headed）。
本次只复测 FOLDER-025、027、028、029、023，未重跑整个文件夹模块。按每条用例最新结果合并：**3通过、2失败**；发布验收仍未通过。

## 最新结果

|用例|最新结果|定位与处理|证据运行|
|---|---|---|---|
|FOLDER-025 最近打开／与我共享|通过|接收方共享列表为虚拟列表，历史目录多时目标未渲染。先搜索本用例目录，再进入并清除搜索；实际双账号UI复测通过。|FOLDER-diagnosis-20261120|
|FOLDER-027 单文件同步并查看事项|失败，验收要求未满足|脚本TypeError已修复。手动同步、任务、计算节点、收录和“查看知识”均成功；未生成要求的事项，保留失败。|FOLDER-knowledge-diagnosis-20261120|
|FOLDER-028 递归目录同步|通过|父目录及子目录两文件均通过UI提交，分别由节点1执行成功且write_status=embedded；从任务详情打开首个文件的知识内容。|FOLDER-knowledge-diagnosis-20261120|
|FOLDER-029 同步终态与异常追踪|通过|本次任务由节点1执行成功，任务详情和知识结果可打开。此次走成功分支，没有注入错误；原失败证据保留。|FOLDER-knowledge-diagnosis-20261120|
|FOLDER-023 共享删除与回收站|失败，业务缺陷再次复现|接收方删除共享文件后，接收方与原所有者回收站均含同一文件。保留原断言，不跳过；已有缺陷任务18，本次没有重复提交。|FOLDER-diagnosis-20261120|

## TypeError 的根因和修复

原代码用 `'/sync-knowledge' in response.url` 等待响应，因此会误匹配 `POST /api/v1/productions/{id}/sync-knowledge-diagnostics`。该诊断接口正常返回 `data: true`，随后对布尔值执行 `item['production_id']=...` 导致 TypeError。

现在只匹配 POST 和完整路径 `/api/v1/productions/{id}/sync-knowledge`，同时断言 data 为对象且包含 task_id、instance_id、knowledge_asset_id。真实同步任务在提交时立即登记，之后按返回的 instance_id 追踪对应实例。额外运行了精确路径、排除diagnostics、布尔响应契约检查，均通过。

复测还确认当前个人目录上传会自动收录。新建fixture上传后已显示“取消同步知识库”，直接找“同步知识库”会超时。知识库三条用例现在先对自己创建的文件取消自动收录并登记原自动任务，再刷新页面，通过真实右键菜单执行手动同步。取消只用于建立前置状态，不能代替同步通过。

## FOLDER-027：收录成功但事项未生成

本次使用专门的 bugs.md，包含采购附件预览和库存报表两条完整问题、复现步骤、预期／实际结果、负责人及行动项。

- 空间14312；文件3103；手动任务5133；实例9251；知识资产338；节点1。
- 实例status=succeeded；result_category=sag_pg_commit；write_status=embedded；chunks=3；events=0。
- knowledge_extract_events=false；事项接口未返回事项。
- 从任务详情点击“查看知识”后，实际知识库文件详情已展示测试文档中的问题与行动项正文。
- 当前本地后端 `internal/services/knowledge/pg_factory.go` 将 `sag2_extract_events` 设为 false；前端任务结果支持“知识收录结果”分支。因此当前实现与用户要求的“生成并点击事项”存在差异，不能将收录成功算作此条完整通过。
- 该条使用 `[REQUIREMENT]` 明确失败原因，复现数据保留；没有使用 xfail 或删除事项断言。

028通过仅代表递归提交、两个任务收录成功和首个知识结果查看，不代表所有文件的事项生成或逐个UI查看均已验证。029通过仅代表本次成功终态可追踪，错误分支需使用已有失败证据或另行执行故障场景。

## FOLDER-023：业务失败的原始证据

- 空间14311；文件3102（receiver-delete.md）。
- data.json中 `shared_delete_trash.receiver_entries` 和 `owner_entries` 均含 id=3102。
- 因“仅删除人回收站可见”断言失败，后续恢复分支没有执行；文件删除状态保留用于回归。
- 已有任务18：zleap-os v1.0 → 文件夹；本次未再次创建或更新外部任务。

## 执行记录和数据清理

第一轮五条：1通过、4失败，151.69秒。包含025通过、023复现，知识库三条此时因自动收录导致右键菜单前置失败。

修正前置后第二轮三条：2通过、1失败，91.83秒。027仅因缺少事项失败；028/029通过。两个运行按每条最新结果合并为3通过、2失败，不能相加称为单轮全量结果。

第二轮028/029的专用目录、文件及登记任务按ledger清理，cleanup.json报告deleted_and_purged，issues为空。第二轮027和第一轮023及第一轮菜单失败数据保留；测试会话已注销并验证。没有清空账户回收站。

- 第一轮：[运行报告](../runs/FOLDER-diagnosis-20261120/report.md)、[HTML](../runs/FOLDER-diagnosis-20261120/report.html)、[清理记录](../runs/FOLDER-diagnosis-20261120/cleanup.json)。
- 知识库复测：[运行报告](../runs/FOLDER-knowledge-diagnosis-20261120/report.md)、[HTML](../runs/FOLDER-knowledge-diagnosis-20261120/report.html)、[清理记录](../runs/FOLDER-knowledge-diagnosis-20261120/cleanup.json)。
- 027：[数据与API结果](../runs/FOLDER-knowledge-diagnosis-20261120/tests_folder_test_folder_knowledge.py__test_file_sync_to_task_node_and_knowledge_items_chromium_/data.json)、[任务详情](../runs/FOLDER-knowledge-diagnosis-20261120/tests_folder_test_folder_knowledge.py__test_file_sync_to_task_node_and_knowledge_items_chromium_/task-details.png)、[知识正文](../runs/FOLDER-knowledge-diagnosis-20261120/tests_folder_test_folder_knowledge.py__test_file_sync_to_task_node_and_knowledge_items_chromium_/knowledge-opened.png)。
- 023：[双回收站证据](../runs/FOLDER-diagnosis-20261120/tests_folder_test_folder_permissions.py__test_shared_deletion_in_deleters_trash_and_restore_chromium_/data.json)。

## 重新执行这五条

在项目根目录 PowerShell 执行：

```powershell
$env:PYTHONUTF8='1'
.\.venv\Scripts\python.exe run_tests.py --module folder --stage pre_release --headed --case-id FOLDER-025 --case-id FOLDER-027 --case-id FOLDER-028 --case-id FOLDER-029 --case-id FOLDER-023
```

仍有业务或验收失败时，pytest退出码1和RELEASE_GATE=failed是预期行为。
