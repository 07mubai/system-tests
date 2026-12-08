# 文件夹自动化失败定位与复测（2026-12-04）

目标：os-beta 测试环境。仅调整测试脚本，未自动提交新缺陷。

## 原始错误分类

用户列出的 20 项 ERROR 均发生于 folder_ui 公共前置，不能据此判定 20 个业务功能均有缺陷。旧运行中 Dock/我的文件点击超时，部分为点击完成后等待导航结束。需要结合每项快照和网络诊断判断。

4 项 FAILED 分别涉及 PPT 新建保存、已有 TXT 编辑保存、RSS 采集、RSS 配置启停删除：

- TXT：保存按钮已带 Ctrl+S 提示，旧精确名称失配。
- RSS：页面改为“数据源 → 数据源广场 → RSS”，旧“数据源接入”入口失配。
- PPT：插入标签出现在宿主镜像标题栏，旧 iframe 标签可能被遮挡；另观测到部分无界面 Office 文件加载持续不结束。

## 脚本调整

- folder 登录只验证认证，不额外强制触发文件夹 refs 请求；复用/缓存已打开窗口可能不产生该请求。保存内存登录态后关闭已无用途的登录页。
- 文件夹公共前置显式等待窗口及专用目录；刷新等待当前目录的文件和子目录响应与骨架屏结束，避免刷新提示先出现而数据尚未渲染。
- 新建文档子菜单使用聚焦及右方向键，适配宿主 PPT 标签；保存按钮适配 Ctrl+S 文案。
- RSS 适配数据源广场，仍核验真实采集正文与配置状态。
- 知识同步任务入口兼容 Dock 和桌面“查看任务”，适配消息 App 的自动化任务列表及详情。保留同步必须成功、计算节点、知识索引和查看知识断言。
- 默认应用设置页以文件类型和保存按钮验证就绪，适配标题语义变化。
- setup 错误同样独立采集截图、页面快照、失败请求/页面异常/未完成请求；证据写入脱敏，不记录请求体和认证头。

## 已完成运行

| 运行 | 方式 | 结果 | 说明 |
| --- | --- | --- | --- |
| FOLDER-FIX-20261204-A | 有界面 | 2通过/2失败 | 中间版本 RSS 定位，后续修复 |
| FOLDER-FIX-20261204-B | 有界面 | 6通过/2失败 | TXT/MD/XLSX/HYDOC 和两条 RSS 通过；DOCX/PPT 随后修复 |
| FOLDER-FIX-20261204-C | 有界面 | 2通过 | DOCX、PPT 新建编辑保存及重开 |
| FOLDER-FIX-20261204-FULL | 默认无界面 | 16通过/9业务阶段失败/7前置错误/9未执行 | 反复出现前置超时，结束本轮专用浏览器；最后一项错误来自主动停止浏览器 |
| FOLDER-FIX-20261204-CHROMIUM | 完整 Chromium 无界面 | 2通过/2前置错误 | 重命名、DOCX通过；tags、delete_restore 首页导航超时；不能据此更换默认浏览器 |

FULL 的 results.json 将 9 个 call 失败和 6 个 setup 错误合计为 failed=15，另 1 个浏览器停止记 blocked=1；与 pytest 终端的 9 failed/7 errors 为不同汇总口径。

FULL 清理：16 个用例业务目录清理并清空回收站，16 个失败/中断目录保留复现数据，4 个测试会话已撤销；cleanup.json 无 issues。没有删除用户浏览器。

## 最新复测

| 运行 | 结果 | 说明 |
| --- | --- | --- |
| FOLDER-FIX-20261204-LATEST | 14通过/1失败/2未执行 | 6种文档、已有TXT、Markdown预览、RSS两条、共享入口及核心3条通过；知识任务成功，但入口已迁至消息App自动化，旧独立任务窗口定位失败后停止 |
| FOLDER-FIX-20261204-TASKUI | 1通过 | 适配任务新入口，单文件同步、节点、任务详情、查看知识全部通过 |
| FOLDER-FIX-20261204-REMAINING | 9通过/1失败 | 移动、批量移动、搜索、最近/项目入口、分片上传、folder-r/rw、递归同步、同步终态追溯通过；默认应用设置标题不再有heading语义，已改为表单控件定位，后续单独复测通过 |

| FOLDER-FIX-20261204-DEFAULT | 1通过 | 默认应用选择、保存、API持久化、实际打开目标应用、恢复原偏好全部通过 |

这些为分批定向复测，不能视为一次整个 folder 模块全量通过。旧失败/中断记录保留。

## 最终定向复测结论

按每个 pytest nodeid 的修正后最近一次执行去重：25条通过，其中24条对应用户本次贴出的报错，另1条为重命名复查。没有把旧失败报告改写成通过，也没有声称整个folder模块一次全量通过。此前公共前置间歇性超时的单一根因尚未完全证明；最新这几批无界面执行未复现。

最新四批运行：25个通过执行的业务数据已删除并清空回收站，2个中间版本脚本定位失败目录保留；11个登录会话已撤销。所有cleanup记录均无issues。更早FULL等运行的失败目录仍按既定规则保留。

逐条结果和来源见同目录 folder-retest-20261204.json。

| 用例 | pytest节点 | 最近结果 | 证据来源 |
| --- | --- | --- | --- |
| FOLDER-008 | `tests/folder/test_folder_core.py::test_file_rename_id_and_content[chromium]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-016 | `tests/folder/test_folder_core.py::test_tags_normalize_deduplicate_remove[chromium]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-018 | `tests/folder/test_folder_core.py::test_delete_restore_content_and_name_conflict[chromium]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-004 | `tests/folder/test_folder_documents.py::test_create_edit_first_save_and_reopen[chromium-txt]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-004 | `tests/folder/test_folder_documents.py::test_create_edit_first_save_and_reopen[chromium-md]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-004 | `tests/folder/test_folder_documents.py::test_create_edit_first_save_and_reopen[chromium-docx]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-004 | `tests/folder/test_folder_documents.py::test_create_edit_first_save_and_reopen[chromium-xlsx]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-004 | `tests/folder/test_folder_documents.py::test_create_edit_first_save_and_reopen[chromium-pptx]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-004 | `tests/folder/test_folder_documents.py::test_create_edit_first_save_and_reopen[chromium-hydoc]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-013 | `tests/folder/test_folder_documents.py::test_markdown_preview_contains_body[chromium]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-014 | `tests/folder/test_folder_documents.py::test_existing_text_edit_save_download[chromium]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-030 | `tests/folder/test_folder_rss.py::test_rss_ui_collect_real_articles_and_read_outputs[chromium]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-031 | `tests/folder/test_folder_rss.py::test_rss_ui_disable_enable_delete_configuration[chromium]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-025 | `tests/folder/test_folder_entries.py::test_receiver_shared_entry[chromium]` | passed | FOLDER-FIX-20261204-LATEST |
| FOLDER-027 | `tests/folder/test_folder_knowledge.py::test_file_sync_to_task_node_and_view_knowledge[chromium]` | passed | FOLDER-FIX-20261204-TASKUI |
| FOLDER-028 | `tests/folder/test_folder_knowledge.py::test_folder_recursive_sync_all_files[chromium]` | passed | FOLDER-FIX-20261204-REMAINING |
| FOLDER-029 | `tests/folder/test_folder_knowledge.py::test_sync_terminal_state_and_error_are_traceable[chromium]` | passed | FOLDER-FIX-20261204-REMAINING |
| FOLDER-010 | `tests/folder/test_folder_core.py::test_move_preserves_identity_and_bytes[chromium]` | passed | FOLDER-FIX-20261204-REMAINING |
| FOLDER-012 | `tests/folder/test_folder_core.py::test_batch_move_and_delete_selected_only[chromium]` | passed | FOLDER-FIX-20261204-REMAINING |
| FOLDER-017 | `tests/folder/test_folder_core.py::test_search_name_views_and_reload[chromium]` | passed | FOLDER-FIX-20261204-REMAINING |
| FOLDER-015 | `tests/folder/test_folder_entries.py::test_default_open_app_persist_and_restore[chromium]` | passed | FOLDER-FIX-20261204-DEFAULT |
| FOLDER-025 | `tests/folder/test_folder_entries.py::test_recent_open_and_project_entry[chromium]` | passed | FOLDER-FIX-20261204-REMAINING |
| FOLDER-007 | `tests/folder/test_folder_multipart.py::test_real_multipart_status_complete_download_hash[chromium]` | passed | FOLDER-FIX-20261204-REMAINING |
| FOLDER-020 | `tests/folder/test_folder_permissions.py::test_receiver_real_permission_matrix[chromium-folder-r]` | passed | FOLDER-FIX-20261204-REMAINING |
| FOLDER-020 | `tests/folder/test_folder_permissions.py::test_receiver_real_permission_matrix[chromium-folder-rw]` | passed | FOLDER-FIX-20261204-REMAINING |
