# 文件夹知识同步三条失败排查与复测

日期：2026-11-24。环境：https://os-beta.zleap.com/。

## 原因

原运行 runs/FOLDER-20261124-172419 的 FOLDER-027、028、029 均在 monitor() 查找旧名称“任务管理器”按钮时超时，错误位置 tests/folder/test_folder_knowledge.py:70。当前应用 Dock 入口已改名“任务中心”，应用内部 data-app-id 仍为 task。

原业务结果：027任务5288、028任务5291/5292、029任务5294的指定实例均为 succeeded，compute_node_id=1，write_status=embedded。故本次三项失败由脚本入口定位过期引起。旧报告及其保留的数据不改写。

## 修改

入口限定在“应用 Dock”导航中，以完整名称匹配“任务中心”或历史版本“任务管理器”；记录实际入口标签，继续核验任务详情及查看知识。不放宽同步成功、计算节点、索引结果和知识页面断言；同步失败仍判 failed。027按用户确认口径不要求生成事项。

## 定向复测

运行：runs/FOLDER-KNOWLEDGE-ENTRY-20261124。3 passed，0 failed，0 blocked，40 deselected，耗时35.04秒。本次仅覆盖这三项，不代表文件夹全量或整系统验收通过。

| 用例 | 同步任务 | 结果 |
| --- | --- | --- |
| FOLDER-027 单文件同步并查看知识 | 5326 | 通过：节点执行成功、索引成功、任务详情查看知识打开 |
| FOLDER-028 递归目录同步 | 5329、5330 | 通过：主目录与子目录文件均提交并成功，任务详情查看知识打开 |
| FOLDER-029 同步终态与错误可追溯 | 5332 | 通过：本轮成功终态可追溯，任务详情及知识页面打开；未注入新的失败 |

本轮业务根目录15450、15451、15454均deleted_and_purged，无清理异常；两条测试认证会话revoked_and_verified。截图及每例data.json保存在对应运行目录。原失败运行的证据和保留数据仍保留。

## 重跑命令

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module folder --stage pre_release --case-id FOLDER-027 --case-id FOLDER-028 --case-id FOLDER-029
```
