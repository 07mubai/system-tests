# 文件夹 APP 测试验收结果

> 2026-11-24 知识同步三项定位与复测：当前 Dock 入口已更名“任务中心”，旧脚本查找“任务管理器”导致027/028/029超时；原四个文件同步任务均已成功。脚本已适配当前及历史名称，在测试环境定向复跑3通过、0失败、0阻塞，新增数据清理及会话撤销均完成。仅代表本次三项结果；详见 [定位与复测](folder-knowledge-entry-20261124.md)，运行报告 runs/FOLDER-KNOWLEDGE-ENTRY-20261124/report.html。

> 2026-11-23 验收口径调整：FOLDER-027改为“单文件同步并查看知识”，同步成功并从任务详情打开知识即通过，不再要求生成事项。已按新口径在测试环境定向复跑，1通过、0失败，任务完成并打开知识页面，数据清理完成。报告：runs/FOLDER-027-lifecycle-20261123/report.md。此次仅复跑027，以下历史全量执行结果保留。

> 2026-11-20 五条失败用例定向排查：TypeError、自动收录前置状态和共享虚拟列表已修正。按两轮每条最新结果合并为3通过、2失败：025/028/029通过，027收录成功但缺少要求的事项，023共享删除仍同时进入owner回收站。不是全量结果；详见 [本次定位与复测](folder-failures-20261120.md)。

> 2026-11-19 定向复跑更新：新手引导处理已实现；账号已安装 Gridcraft/Wordcraft，015缺失时自动安装、已有时复用。FOLDER-004六项、014、015、025的每项最新结果合并为9通过、0失败，未重跑完整40项；015/025最新同轮2通过，015复用安装复跑1通过。详见 [引导处理与015排查](folder-onboarding-and-default-app-investigation.md)。下方36通过、4失败为此前继承的历史汇总，不代表最新完整执行结果。

汇总更新：2026-11-19；全量来源：2026-11-18；测试环境：https://os-beta.zleap.com/。本轮未在正式环境执行业务测试；仅在 beta.zexrtq.com 登记缺陷及拉取任务清单。

**历史范围汇总验收不通过：40 个执行项，36 通过、4 失败、0 阻塞。按29个功能组归并：25通过、4失败、0阻塞。**

范围按用户2026-11-19确认调整，继承历史执行证据，本次未重跑业务用例。新汇总见 runs/FOLDER-20261119-scope-adjusted；原44项汇总保留在 runs/FOLDER-20261119-acceptance。

历史44项汇总包含11月18日 full1 全量、FOLDER-030 断言修正复跑、11月19日 FOLDER-021 两类组分享/Agent分支及 FOLDER-026 原生目录选择器探查。当前40项汇总已剔除021、026；每条结果保留 source_run，原始结果和证据不改写。
full1 原始结果为35通过、5失败、2阻塞，耗时297.94秒；RSS复跑1通过，耗时35.25秒。

## 实际覆盖

- 目录导航与新建、命名与重命名、普通导入、真实分片上传及内容哈希、同名保留/替换、复制、移动、批处理。
- TXT、MD、DOCX、XLSX、PPTX、HYDOC新建和编辑后首次保存、下载正文校验、重开；Office重开只校验iframe可见。
- 预览、已有TXT编辑、默认打开应用修改及恢复、标签、搜索、列表/网格、删除恢复和定向永久删除。
- 双账号文件/目录×r/rw/rwx六种权限组合、继承/黑名单/撤销、独立授权、目录所有权移交。
- 最近使用、项目文件入口、与我共享；项目文件入口用例未建立独立项目写入fixture。
- 历史组分享（FOLDER-021，已移出当前自动化范围）：消息UI创建群组；API创建项目后，从项目UI环境→成员邀请接收方。两类组均对目录和文件UI只读授权，核验成员读取正文、组外拒绝、禁止修改、接收方UI可见和子文件可见、撤销后读取拒绝和共享入口消失。项目UI创建、组rw/rwx和同企业组外账号未覆盖。
- 文件及递归目录右键同步知识库→任务管理器→计算节点→真实任务终态与任务详情。
- 用户提供RSS源的连接预览、采集、标题/链接/正文实质片段校验，以及配置停用/启用/删除。

通过只代表实际断言的分支；完整逐项限制见 docs/folder-automation-coverage.md。其他 APP 未在本轮业务验收中执行。

## 失败与复现数据

| 用例 | 结果及原因 | 保留数据 |
|---|---|---|
| FOLDER-027 单文件同步 | failed；任务终态失败，内容分析服务暂时不可用 | 空间13618；文件2682；任务5080；实例8944；资产312 |
| FOLDER-028 递归目录同步 | failed；两文件均提交任务后终态失败，同一内容分析错误 | 空间13619/13620/13621；文件2683/2684；任务5081/5082；实例8945/8946；资产313/314 |
| FOLDER-029 同步终态与异常追踪 | failed；异常可追踪，但同步未成功，不能判为通过 | 空间13622；文件2685；任务5083；实例8947；资产315 |
| FOLDER-023 共享删除与回收站 | failed；接收方删除后owner回收站也出现，与手册仅删除人可见不一致，已登记任务18（zleap-os v1.0 → 文件夹，待开发，优先级中） | 空间13633；文件2695，保留删除状态 |

知识库4个任务均记录compute_node_id=1，进度55，retry_count=3。已打开任务详情“同步产生的事项”区域并留存截图；未完成成功生成事项、点击事项和查看知识内容的验收。同步失败按用户要求直接failed，未使用xfail。

## FOLDER-023 缺陷提交

2026-11-19 已通过官方 zleap-task CLI，以用户指定账号提交至 https://beta.zexrtq.com/ 的「zleap-os v1.0」清单「文件夹」分组。任务ID：18；标题：[FOLDER-023] 接收方删除共享文件后，文件同时出现在所有者回收站；状态：待开发；优先级：中。

已回读确认标题、清单、分组及描述一致；三个附件均已上传：FOLDER-023-evidence.json、data.json、failure.png。截图仅作页面上下文，双回收站现象以原始HTTP断言为据。故障证据来自 os-beta 环境，本次未在正式环境复跑。

提交前完整导出7条任务，提交后完整导出8条任务，未按完成状态筛选。文件位于 task-sync/20261119-zleap-os-v1.0/before 和 after；创建回执及回读结果同目录保留。缺陷原稿见 bugs/FOLDER-023.md。失败复现数据保留用于回归。

## 当前范围排除与手工项

- FOLDER-021 暂不纳入自动化；历史消息组、项目组通过证据保留。Agent已有全部文件夹操作权限，无需共享，不再列为阻塞。
- FOLDER-026 改由手工校验，状态为待人工执行；步骤见 docs/folder-manual-checklist.md，不计入自动化门禁。

## 本次账号与执行边界

两类组分享使用普通部门成员：owner=test-user-03、receiver=test-user-04；组外校验使用另一企业的普通成员test-user-07。未使用超管完成分享功能断言。删除消息群组残留权限组时，普通owner被组织权限接口拒绝（40300），才使用权限账号定向删除登记的专用组。11月18日全量仍为当时企业管理员/负责人账号结果，未将其描述为普通账号全量结果。

## RSS断言修正与复跑

full1中的RSS正文与预览首40字符不一致：预览多了发布方导语，实际下载正文与摘要后续段落一致。已修正为在分隔线后的实际正文中匹配摘要的连续实质片段（当前源40个规范化字符），排除标题和元信息。仍要求链接、标题、正文长度、源摘要匹配及真实采集成功。复跑FOLDER-030通过，并登记匹配片段。原误判不登记为产品bug。

## 清理与保留

- full1的36组非失败业务fixture已按ID清理；5组当时失败的fixture先保留。RSS复跑fixture也已清理。
- 复核RSS断言后，原误判空间13636、文件2696/2697、配置101、任务5084已定向删除、永久清理并核验查询不可见。
- 31组历史脚本故障遗留/不完整清理已按原始账本ID和目录归属逐项清理，记录在独立处置账本；原历史报告不改写。
- 当前4项产品失败/需求差异的复现数据继续保留；历史知识库、共享回收站差异和RSS外部超时数据继续保留，失败RSS配置停用。
- 本轮全量与RSS复跑共7个登记的认证会话均已撤销并核验。清理脚本使用的会话亦已撤销；审计数据允许留存。

- 11月19日两类组分享成功fixture（根空间13681、13684）均已清理；本地选择器blocked用例数据亦已清理。
- 本次脚本定位错误及探查遗留共12份账本对应对象，另加残留组2001，已按ID清理并核验；处置不改历史原始报告，不涉及4项产品失败复现数据。
- 组分享登记的6个认证会话、处置脚本登记的2个会话均已撤销并核验。

## 逐功能组结果

| 功能组 | 结果 | 执行项数 |
|---|---|---|
| FOLDER-001 | passed | 1 |
| FOLDER-002 | passed | 1 |
| FOLDER-003 | passed | 1 |
| FOLDER-004 | passed | 6 |
| FOLDER-005 | passed | 1 |
| FOLDER-006 | passed | 1 |
| FOLDER-007 | passed | 1 |
| FOLDER-008 | passed | 1 |
| FOLDER-009 | passed | 1 |
| FOLDER-010 | passed | 1 |
| FOLDER-011 | passed | 2 |
| FOLDER-012 | passed | 1 |
| FOLDER-013 | passed | 1 |
| FOLDER-014 | passed | 1 |
| FOLDER-015 | passed | 1 |
| FOLDER-016 | passed | 1 |
| FOLDER-017 | passed | 1 |
| FOLDER-018 | passed | 1 |
| FOLDER-019 | passed | 1 |
| FOLDER-020 | passed | 6 |
| FOLDER-022 | passed | 1 |
| FOLDER-023 | failed | 1 |
| FOLDER-024 | passed | 1 |
| FOLDER-025 | passed | 1 |
| FOLDER-027 | failed | 1 |
| FOLDER-028 | failed | 1 |
| FOLDER-029 | failed | 1 |
| FOLDER-030 | passed | 1 |
| FOLDER-031 | passed | 1 |

## 证据位置

- 当前范围汇总：runs/FOLDER-20261119-scope-adjusted/results.json、report.md。
- 原44项历史汇总：runs/FOLDER-20261119-acceptance/results.json、report.md、report.html。
- 消息组/项目组通过及Agent阻塞原始报告：runs/FOLDER-20261119-groups5/report.html；逐项data.json记录授权/撤销断言与清理。
- 本地目录驱动证据：runs/FOLDER-20261119-groups-local2/tests_folder_test_folder_entries.py__test_real_local_directory_picker_chromium_/data.json；独立探查runs/local-driver-probe/probe.json。
- 本次脚本故障及探查数据处置：runs/FOLDER-group-disposition-20261119-105102-440102/disposition.json。

- 全量原始报告：runs/FOLDER-20261118-full1/report.md 与 report.html。
- RSS复跑：runs/FOLDER-20261118-rss-bodyfix/report.md 与 report.html。
- 历史处置：runs/FOLDER-history-disposition-20261118-191429-106320/disposition.json。
- RSS误判处置：runs/FOLDER-rss-disposition-20261118-191532-430983/disposition.json。
- 每项失败的data.json、failure.png、task-details.png及task-ui.txt位于全量轮次对应用例子目录。
- 执行代码：tests/folder；辅助：support/folder.py、support/folder_report.py；入口：run_tests.py。

复跑命令：

```powershell
cd C:\python\pytest-auto-sys
.\.venv\Scripts\python.exe run_tests.py --module folder
.\.venv\Scripts\python.exe run_tests.py --module folder --case-id FOLDER-027 --case-id FOLDER-028 --case-id FOLDER-029
```
