# MESSAGE-038 技能列表账号差异根因（2026-12-01）

环境：os-beta.zleap.com。通过用户已有 SSH 授权只读检查 beta-11 的后端日志与 MySQL；业务层仅登录、读取、撤销本轮登录会话，没有修改技能数据、数据库参数、索引、部署或服务状态。

## 已确认结论

`test-user-03` 的技能列表返回业务码 50000，直接原因是 MySQL 1038：`Out of sort memory, consider increasing server sort buffer size`。异常发生在 `t_skill` 数据库查询，早于技能 JSON 解析、响应模型转换、页面装配操作。

2026-12-01 17:56:02.914（Asia/Shanghai），trace_id `1132f7f545bbc493`；路由 `/api/v1/skills-hub/mine`，HTTP 200、业务码 50000。部署日志定位 `internal/services/skillhub/list.go:354`。

部署镜像：`harbor.zleap.com.cn/zleap-local/zleap-os:v2-202612011601-stable-go`；镜像 revision：`0c50496a68977c571309882f52ec8b4d342c99b8`。
本机源码快照 revision：`a4e0d2ffb162de37da661660caae1b5511991b3f`，对应查询当前位于 `internal/services/skillhub/list.go:354`。本机版本与部署版本不同，现场日志和现场执行计划为本次根因证据。

## 为什么账号结果不同

|对照|旧账号 test-user-03（user_id=1667）|用户提供账号（user_id=1237）|
|---|---|---|
|接口结果|50000 服务内部错误|0 查询成功，39个技能|
|本次 active 自建技能|0|15|
|active 安装关系|0|0|
|共同返回的内置技能|24|24|
|执行计划|index_merge，使用 ix_skill_builtin_catalog / ix_skill_creator；Using filesort|PRIMARY 索引扫描；无需额外 filesort|

后端按 `entity_status='active' AND (source_type='builtin' OR creator_id=当前用户)` 取 `SELECT *` 并 `ORDER BY id ASC`。MySQL 根据条件中的用户数据分布选用了不同执行计划。旧账号触发 filesort；新账号沿主键顺序扫描。这是本次捕获的执行计划，不能视为永久固定的账号行为。

MySQL 版本 8.0.39，现场 `sort_buffer_size=262144`（256 KiB）。24个 active 内置技能的 `manifest_json` 共 7,466,353 字节，最大单条 1,582,899 字节。较大的技能包括 office_pptx、office_docx、office_xlsx 和 csv_dashboard；其 manifest 中承载技能包，`SELECT *` 带入这些大字段。大字段查询遇到额外排序时触发排序内存错误。

## 只读查询对照

所有对照使用同一应用数据库身份，通过 `START TRANSACTION READ ONLY` 开始、`ROLLBACK` 结束，没有设置全局或会话参数。成功查询的大字段只在诊断进程内接收统计字节数，没有输出或存档技能正文。

|查询|结果|
|---|---|
|旧账号原始 `SELECT * ... ORDER BY id ASC`|1038，Out of sort memory|
|新账号相同查询结构，creator_id=1237|成功，39行|
|旧账号 `SELECT *` 去掉 ORDER BY|成功，24行|
|旧账号保留 ORDER BY，但仅选 id/skill_key/skill_name|成功，24行|

另一次按 manifest 长度排序的辅助 SELECT 也遇到 1038；随后用无排序的小字段查询并在诊断进程中排序获得长度统计，没有调整数据库配置。

## 建议修复位置

后端技能列表查询需要避免让包含完整技能包的大字段参与数据库额外排序。此方法最终仍按 ID 升序返回，可考虑移除数据库 `Order("id ASC")`，查询后在 Go 内对 `[]entity.TSkill` 按 ID 排序，随后继续既有 reconcile/items 流程；或者先查询有序的小字段 ID，再读取完整实体并按 ID 顺序组装。修复后应覆盖上述两个账号及多条大技能包数据。

单纯增大 sort_buffer_size 属于容量缓解，不能据此证明查询根因已消除，也需要评估并发连接的内存成本。本次只定位，尚未实施任何产品修复。

## 证据

- [服务端错误与实际 SQL](../runs/MESSAGE-038-ROOTCAUSE-20261201/server-error-evidence.txt)
- [数据库参数、执行计划与数据大小](../runs/MESSAGE-038-ROOTCAUSE-20261201/database-evidence.txt)
- [原查询与三个变体结果](../runs/MESSAGE-038-ROOTCAUSE-20261201/query-variant-results.txt)
- [用户提供账号 UI 完整流程报告](../runs/MESSAGE-038-USER-20261201-173036/report.html)


## 2026-12-01 18:06 再次复测（Asia/Shanghai）

在测试环境重新登录 `test-user-03`（user_id=1667），同一会话顺序调用 `/api/v1/skills-hub/mine` 三次，未进行并发压测。

|请求时间|HTTP|业务码|接口耗时|trace_id|
|---|---|---|---|---|
|18:06:25.559|200|50000 服务内部错误|6.0ms|82e17a5d688a6af5|
|18:06:25.565|200|50000 服务内部错误|5.9ms|144b5f0bca45cfbe|
|18:06:25.571|200|50000 服务内部错误|7.5ms|7055f940bace5a28|

三条 trace 均在部署后端日志匹配到 MySQL 1038 `Out of sort memory`，SQL仍为 `SELECT * ... (source_type = 'builtin' OR creator_id = 1667) ORDER BY id ASC`。18:06:46 的只读 EXPLAIN 仍为 index_merge，索引 ix_skill_builtin_catalog / ix_skill_creator，含 Using sort_union、Using where、Using filesort。sort_buffer_size 仍为 262144（256KiB）；部署镜像与上一轮一致。

18:06:46 附近的负载快照：Threads_running=2、Threads_connected=14，MySQL容器CPU 2.84%，内存2.092GiB/4GiB；后端CPU 0.86%。采样发生在接口请求后约21秒，只能说明邻近采样时未观察到明显高负载，不能精确代表接口请求瞬间或此前历史压力。结合上轮原SQL/无ORDER/小字段查询的只读对照，目前证据支持查询自身的额外排序与大字段触发内存错误，不支持“只有高压才出错”。

执行计划不是按账号永久绑定。账号ID作为查询条件，会改变匹配数量和成本估算；数据分布、索引、统计信息、优化器配置变化后，计划可能改变。当前数据与配置下，17:56与18:06两轮该账号均选到同一路径并失败；无法承诺其在所有时间都采用此计划。

本次登录已登出，随后 `/api/v1/auth/me` 返回业务码40100“凭据已登出”。未产生业务数据，未修改数据库参数、索引或服务。

证据：[接口三次结果](../runs/MESSAGE-038-RECHECK-20261201-180624/api-recheck.json)、[当前执行计划、负载与对应日志](../runs/MESSAGE-038-RECHECK-20261201-180624/server-recheck.txt)。


## 2026-12-01 新版复测：18:48（Asia/Shanghai）

用户更新版本后，重新登录 test-user-03（user_id=1667），顺序请求技能列表接口三次，全部返回 HTTP200、业务码50000“服务内部错误”。请求时间均为18:48:11，耗时分别6.5ms、5.7ms、25.5ms。

对应 trace_id：9f9ea952c3b1706c、01364e24cb18aa1a、baddcae72aa87ee7。三条均在后端日志匹配 MySQL1038：Out of sort memory，位置 internal/services/skillhub/list.go:354。实际SQL仍为 SELECT * FROM t_skill WHERE entity_status = 'active' AND (source_type = 'builtin' OR creator_id = 1667) ORDER BY id ASC。

已确认部署版本变化：镜像 v2-202612011825-stable-go，revision 252bbd335f5f24c18fc6780615c084f268fe557d；容器启动于2026-12-01 18:43:07 +08:00，早于本次请求。因此本次仍失败的结果来自更新后的部署。之前版本为v2-202612011601-stable-go。

结论：当前新版仍可复现该账号技能列表错误，MESSAGE-038本项接口回归未通过。本轮没有重跑完整UI装配链路。登录会话已登出，随后auth/me返回40100“凭据已登出”，未新增业务数据、未修改数据库或服务。

证据：[接口结果](../runs/MESSAGE-038-RECHECK-20261201-184811/api-recheck.json)、[新版镜像与对应错误日志](../runs/MESSAGE-038-RECHECK-20261201-184811/server-recheck.txt)。


## 2026-12-01 19:54 再次复测（Asia/Shanghai）

重新登录test-user-03（user_id=1667），在os-beta.zleap.com顺序请求/api/v1/skills-hub/mine三次，均为HTTP200、业务码50000“服务内部错误”。请求时间19:54:22.989、19:54:23.009、19:54:23.015；耗时20.0ms、6.1ms、25.1ms。

三个trace_id：3e1be6428dffab76、dc8fa10b57681c48、0e7a79d9caae81c8，均在服务端匹配到MySQL1038 Out of sort memory，位置internal/services/skillhub/list.go:354，查询仍包含SELECT *和ORDER BY id ASC。

部署核验：该请求命中的后端容器zleap-os，镜像v2-202612011825-stable-go，revision 252bbd335f5f24c18fc6780615c084f268fe557d，启动时间2026-12-01 18:43:07 +08:00。镜像、revision和启动时间均与18:48复测时一致，当前证据未显示该后端已切换到更晚的版本。未检查其他服务或前端是否更新，不能据此断言整体发布未发生。

结论：当前测试环境该账号的技能接口仍失败；同时需核对预期修复版本是否已部署到os-beta对应后端。本次仅验证接口和日志，没有重跑UI装配流程。

本次登录已登出，随后auth/me返回40100“凭据已登出”，未新增业务数据或修改服务。

证据：[接口结果](../runs/MESSAGE-038-RECHECK-20261201-195422/api-recheck.json)、[版本与日志](../runs/MESSAGE-038-RECHECK-20261201-195422/server-recheck.txt)。


## 2026-12-01 20:05 新版复测通过：技能列表接口（Asia/Shanghai）

重新登录test-user-03（user_id=1667），在os-beta.zleap.com顺序请求/api/v1/skills-hub/mine三次，均返回HTTP200、业务码0“查询成功”，每次list包含24个技能。耗时分别309.3ms、280.8ms、278.8ms。

三个trace_id：ed4bfe46ac374ebb、2ff67e7999ac11dd、7c1fdcf02c64cfbe，全部在后端日志匹配成功访问记录（biz_code=0）。20:05:25至20:05:40日志窗口内，Out of sort memory匹配数为0。

部署版本确认已变化：镜像v2-202612011947-stable-go，revision 8c7999ed0d240acc1f355a879ae92eedf0aa846f，容器启动时间2026-12-01 19:57:37 +08:00。此前19:54失败时为v2-202612011825-stable-go。

结论：该账号此前的技能列表接口报错本轮未再复现，接口回归通过。本轮验证范围为重新登录、三次接口读取、当前部署和对应日志核验；未重跑页面技能装配、刷新、新话题和移除的完整UI流程，不改写消息模块全量统计或外部缺陷任务状态。

本次登录已登出，随后auth/me返回40100“凭据已登出”。未新增业务数据，未修改数据库、参数或服务。

证据：[接口结果](../runs/MESSAGE-038-RECHECK-20261201-200530/api-recheck.json)、[新版与成功日志](../runs/MESSAGE-038-RECHECK-20261201-200530/server-recheck.txt)。
