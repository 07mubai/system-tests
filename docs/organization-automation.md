# 企业管理（组织）自动化覆盖

模块入口：`--module organization`。默认环境 `https://os-beta.zleap.com/`，发版前回归。

## 用例与路径

| 用例 | 路径 | 主要断言 |
| --- | --- | --- |
| ORG-001 | 部门与成员主链路 | 建父子部门、`parent_id` 挂载、部门树可见、改名读回、有启用成员时 purge 返回 40900、停用成员后子/父部门可 purge |
| ORG-002 | 用户生命周期 | 建用户落根部门、昵称编辑读回、停用/启用状态、用户页昵称搜索、`#entity_status` 已停用筛选、调整部门读回 |
| ORG-003 | 组与授权 | 建组、改名、加/移除成员读回、`organization` 白名单按组授权读回 `perm_mask`、撤销后消失 |
| ORG-004 | 审计闭环 | `action=department.create` 轮询命中、`keyword` 命中部门名、字段完整、详情接口可读、审计页可进入 |
| ORG-005 | 企业隔离与入口裁剪 | 企业管理员无权限配置/访问概览、本企业部门可读、跨企业部门 40300、成员无入口且用户列表 40300、访客部门为空且无入口 |
| ORG-006 | 用户反馈冒烟 | 成员 UI 提交返回反馈编号、超管反馈管理列表可见该条、接口读回标题与「待处理」 |

每条用例在 `finally` 中回收自建数据，回收结果写入 `cleanup.json`，夹具与回执写入
`organization-evidence.json`。用例号在 `support/organization_scope.py` 固定，历史编号不复用。

## 账号前置

账号按目标地址隔离，写在 `config/settings.local.json` 的 `environment_profiles`。本模块使用：

| 角色 | 默认来源 | 用途 |
| --- | --- | --- |
| super | `permission_cleanup_account` | 组织写操作、审计、反馈管理 |
| enterprise | `organization_account_aliases.enterprise` | 企业管理员视野与跨企业只读 |
| member | `organization_account_aliases.member` | 无入口校验、反馈提交 |
| guest | `organization_account_aliases.guest` | 无入口、空部门列表 |

缺少角色时该执行项记为 `[BLOCKED]`，不计通过。账号角色文本只用于选账号，真实权限以登录后的接口结果为准。

## 线上实测契约（2026-12-11）

| 项 | 契约 |
| --- | --- |
| 部门创建/改名 | `dept_name`；响应 `id` 为字符串 |
| 部门成员 | `POST /departments/{id}/members`，`add_user_ids` / `remove_user_ids` / `target_dept_id` |
| 建用户带部门 | 请求带 `department_id` 即建立成员关系；再次 add 返回 `40900` 无实际变更 |
| purge 阻止 | 启用成员 → `40900 部门仍有成员，请先转移成员后再删除` |
| 白名单 | `PUT /app-access/{app}/whitelist`，body `{subject_type, subject_id, perm_mask}`；DELETE 才带主体路径 |
| 组授权读回 | `GET /app-access/{app}/members` → `whitelist[]`；组走 `/subjects/group/{id}/access` 返回 410 |
| 审计 | `GET /audit-logs` → `{list,page,page_size,total}`；`action`、`keyword` 均生效 |
| 入口识别 | 搜索按钮可访问名「聚焦搜索」；应用条目用描述「维护部门、成员、负责人」识别，避免命中「企业管理系统设置」 |

契约常量集中在 `support/organization.py`，选择器集中在 `pages/organization_page.py`。

## 执行

```powershell
.\.venv\Scripts\python.exe run_tests.py --module organization --collect-only
.\.venv\Scripts\python.exe run_tests.py --module organization
.\.venv\Scripts\python.exe run_tests.py --module organization --case-id ORG-001
```

常用环境变量：

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `ORG_ROOT_DEPT_ID` | `5` | 新用户挂靠的本企业根部门 |
| `ORG_OWN_DEPT_ID` | `5` | 企业管理员可读的本企业部门 |
| `ORG_CROSS_DEPT_ID` | `6` | 企业管理员应被拒绝的跨企业部门 |
| `ORG_FIXTURE_PASSWORD` | `StAuto@2026` | 新建测试用户密码 |

## 未自动化

1. **跨企业写**：共享环境需显式授权，未纳入自动用例；只在 ORG-005 断言跨企业读为 40300。
2. **审计详情抽屉 DOM**：界面详情结构未固化，ORG-004 只断审计页可进入，详情走接口。
3. **部门树缩进与拖拽排序**：DOM 未固化，只断节点可见。
4. **用户删除**：接口无删除能力，清理只能停用；每轮会在环境中留下已停用的 `qaorg*` 账号。
5. **反馈完整处置链路**：由 `feedback` 模块（FBK-001～011）覆盖，本模块只做提交与查看冒烟。
