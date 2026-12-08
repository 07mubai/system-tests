> 仓库副本：已移除账号、密码及联系方式；实际账号请使用本地配置。

# zleap os-beta 文件夹 App 功能逻辑与接口调用手册

> 用途：给系统内 Agent 执行文件夹（空间 / 文件）相关操作时作为「功能逻辑 + 接口调用」依据。
> 来源：2026-11-17 文件夹 app 完整实测（成员B 为主、成员C 配合验证共享与权限），以及 11-06～11-16 消息 App 测试中顺带覆盖的空间、项目、引用文件、外部群归档、数据源等内容。
> 所有接口、请求体、返回码都来自实测抓包；标「推测」的未直接验证。缺陷清单另见《文件夹app测试报告-20261117.md》，本手册只在「已知行为」里提示会影响调用结果的点。

---

## 目录

1. 环境与通用约定
2. 核心概念：空间、文件、权限
3. 窗口结构与入口
4. 右键菜单与快捷操作
5. 文件夹（空间）操作
6. 文件操作：新建、导入、上传
7. 重命名、复制、剪切、移动、另存、拖拽
8. 删除与回收站
9. 打开、预览、编辑、下载、默认应用
10. 显示简介（属性）与标签
11. 共享与权限
12. 转移所有权
13. 搜索、筛选、排序、视图
14. 最近使用 / 项目文件 / 与我共享 / 本地文件
15. 知识库同步
16. 数据源接入
17. 与其他模块的联动
18. 错误码字典
19. 已知行为与注意事项
20. Agent Playbook（推荐调用流程）
21. 附录：UI 自动化要点

---

## 1. 环境与通用约定

| 项 | 值 |
|---|---|
| 站点 | https://os-beta.zleap.com/ |
| API 前缀 | `/api/v1` |
| 鉴权 | 请求头 `authorization: Bearer <JWT>`（从页面任意 `/api/v1/` 请求头里取） |
| 返回 | HTTP 200 + `{code, message, data, events?}`；`code=0` 成功；4xxxx 业务拒绝；404 为 `{"detail":"Not Found"}`（接口不存在） |
| 文件地址 | `file_url` 是内网 MinIO 预签名 http 地址（`http://192.168.110.11:9000/...`），前端经 blob 代理显示 / 下载；Agent 读文件内容应走 `/files/read` 而不是 `file_url` |

测试账号（密码 `[REDACTED]`）：成员B [PHONE]（user 1673，个人空间 12157）、PW测试成员C [EMAIL]（user 1791，个人空间 13384）、成员A [PHONE]（1667）。

调用方式（页面内）：

```js
const api = async (method, path, body) => {
  const r = await fetch('/api/v1' + path, {
    method,
    headers: { authorization: AUTH, 'content-type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return r.json();
};
// 上传（multipart，不要手动设 content-type）
const upload = async (spaceId, file) => {
  const fd = new FormData();
  fd.append('file', file);          // File 对象
  fd.append('space_id', spaceId);
  return (await fetch('/api/v1/productions/upload', { method: 'POST', headers: { authorization: AUTH }, body: fd })).json();
};
```

写操作的返回里常带 `events`：`production.created / updated / deleted / restored`、`production.tags.updated`、`permission.changed`、`task.update` 等，可用来确认副作用。

---

## 2. 核心概念

### 2.1 空间（Space）= 文件夹

系统里「文件夹」「项目空间」「会话空间」「AI 同事空间」「组织空间」都是空间，统一用 `/spaces` 接口。空间对象字段：

| 字段 | 含义 / 实测取值 |
|---|---|
| `id`、`name`、`parent_id`、`owner_id` | |
| `space_kind` | `personal`（个人）、`team`（项目 / 组织） |
| `purpose` | `root`（个人根空间、AI 同事空间）、`desktop`（桌面）、`folder`（普通文件夹）、`project`（项目空间）、`org`（组织空间）；会话空间等另有取值（未逐一记录） |
| `visibility` | `private`、`members` |
| `anchor_type` | `account`（个人根）、`parent`（挂在父空间下的子文件夹 / Desktop）、`agent`（AI 同事空间）、`project` |
| `carrier` | `object`（对象存储）、`node`（计算节点，项目空间） |
| `perm_mask` | 当前用户对它的权限：`r` / `rw` / `rwx` |
| `access_source` | `owner`（我是所有者）或共享来源 |
| `shared_by`、`shared_by_name` | 共享人 |
| `tags`、`file_size`、`knowledge_sync_flag`、`orphan_flag`、`group_id`、`perm_group`、`perm_other`、`default_perm_kinds`、`version`、`created_at`、`updated_at` | |

各类空间的来源：

| 空间 | 产生方式 | 所在位置 |
|---|---|---|
| 个人根空间「X的空间」 | 账号创建时 | 「我的文件」根 |
| Desktop | 账号创建时（管理员新建的账号可能缺失） | 我的文件下，purpose=desktop |
| AI 同事空间「X的超级助手的空间」 | 创建 AI 同事时，含 SOUL.md、日记等 | 我的文件下，anchor_type=agent |
| 普通文件夹 | 用户 / AI 新建 | 任意空间下 |
| 项目空间「项目名的空间」 | 新建项目时自动建 | 「项目文件」 |
| 会话空间 / 群聊共享空间 | 建群、单聊时自动建；聊天附件存这里 | 「与我共享」（群聊共享空间） |
| 组织空间「Zleap部门空间」 | 部门自带 | 「与我共享」 |
| 外部群归档 | 绑定飞书 / 钉钉外部群时生成 | 我的文件下，以 .md 文件形式出现 |

### 2.2 文件（Production）

文件在系统里叫「产出 production」。文件对象字段：

`production_id, space_id, producer_type, producer_id, producer_name, production_type(document/image…), object_key(space/<空间>/<类型>/<日期>/<hash>_<文件名>), content_revision, thumbnail_key, file_url, file_name, file_size, mime_type, summary, version, created_at, tags, sync_to_knowledge_flag, knowledge_sync_status, requester_user_id, artifacts_json, task_instance_id, access_source, perm_mask, share_scope, shared_by, shared_by_name, space_access_source, space_shared_by, space_shared_by_name, locatable`

- 覆盖上传后 `version` 递增（v2），列表视图会显示「v2」。
- 同一目录允许出现同名文件（移动时不查重），名字不能当唯一键，**一律用 `production_id` 操作**。

### 2.3 权限模型

- `perm_mask`：`r` 查看、`w` 编辑、`x` 管理。分享时三档：查看（必选）、编辑、管理。
- 授权主体：`user`（同企业用户）、`group`（自己所在的部门、群聊）、`agent`（自己的 AI 同事）。
- 规则：允许访问（whitelist）、拒绝访问（blacklist），**拒绝优先于允许**。
- 文件夹授权对其中文件生效；也可对单个文件单独授权。
- 详见第 11 节。

---

## 3. 窗口结构与入口

窗口 `.ds-window[data-app-id="space"]`（可同时开多个，见「在新窗口打开」）。

| 区域 | 内容 |
|---|---|
| 左侧导航 | 最近使用；个人：我的文件（右侧「新建」按钮 = 在个人根空间新建文件夹）；其他：项目文件、与我共享、本地文件、数据源接入、回收站 |
| 顶栏 | 返回、前进、面包屑「空间路径」、视图模式（图标视图 / 列表视图）、「搜索空间内容」 |
| 搜索筛选栏（输入搜索词后出现） | 范围：当前入口 / 我的空间 / 全部可访问空间；类型：全部、文档、音频、图片、表格、视频、引用；标签：所有标签 / 输入标签名 |
| 列表视图列 | 名称（搜索结果下方显示完整路径）、大小（可排序）、格式、修改时间（可排序）、状态（知识库：未同步 / 同步中 / 已同步 / 同步失败） |
| 底栏 | 「空间内项目：N/N」「共 N 个可见空间」 |
| 卡片标签 | 被共享的条目显示「共享」「来自 X」；文件夹显示「目录」；共享文件夹图标带人像 |

相关独立窗口：`property`（显示简介 / 管理共享）、`trash`（回收站）、`cloud-doc`（文档编辑器）、`knowledge-search`（知识库）、`system`（系统设置 → 默认应用）。

---

## 4. 右键菜单与快捷操作

| 位置 | 菜单项 |
|---|---|
| 内容区空白处 | 粘贴（剪贴板里有文件时）、新建文件夹、新建文档 ›、导入文件、重新载入（「我的文件」根目录为「数据源接入」） |
| 新建文档 › | Word 文档（.docx）、电子表格（.xlsx）、演示文稿（.pptx）、文本文档（.txt）、Markdown（.md）、合议文档（.hydoc） |
| 文件夹（所有者） | 打开、在新窗口打开、复制、剪切、移动至...、另存至...、重新命名...、新建文档 ›、分享... ›、转移所有权...、显示简介、同步知识库、移到回收站 |
| 文件（所有者） | 打开、打开方式 ›、复制、剪切、移动至...、另存至...、下载、重命名、在知识库中查看、分享... ›、显示简介、同步知识库、移到回收站 |
| 文件（被共享，读写） | 同上，但没有「分享」「转移所有权」 |
| 多选（Ctrl+点击） | 打开、复制、剪切、移动至...、另存至...、移到回收站 |
| 分享... › | 用户、组、智能体、管理共享 |
| 打开方式 › | 云文档、设置默认应用…、在应用中心查找… |
| 回收站中的条目 | 文件：恢复文件、彻底删除文件；文件夹：恢复空间、彻底删除空间 |

快捷操作：双击打开；拖拽文件到文件夹 = 移动；Ctrl+C 复制（提示「已复制 1 项」）；Ctrl+A 全选；Enter 打开。F2、Delete 无效。

---

## 5. 文件夹（空间）操作

| 操作 | 接口 | 请求 | 返回 / 规则 |
|---|---|---|---|
| 列子空间 | GET `/spaces?parent_id=<id>&limit=100` | 可加 `&tag=<标签>` | `data` 为空间数组；无权访问时返回空数组（不报错） |
| 列子空间（另一写法） | GET `/spaces/{id}/children?limit=100` | | |
| 空间详情 | GET `/spaces/{id}` | | 无权 40300「无权限访问该空间: space_id=… action=r」 |
| 空间内容（文件摘要） | GET `/spaces/{id}/contents?limit=100` | | `list[{content_type:"production",id,space_id,title,summary,preview(缩略图 key),created_at,created_by}]`；无权 40300 |
| 引用关系 | GET `/spaces/{id}/refs` | | 打开空间时前端会调 |
| 我的所有空间 | GET `/spaces` | | 个人根、AI 同事空间等 |
| 分页空间（按类型） | GET `/spaces/paged?page=1&page_size=100&source=all&space_kinds=project` | | 「项目文件」入口用 |
| 新建文件夹 | POST `/spaces` | `{"name":"…","parent_id":"<父空间id>"}` | 成功返回空间对象（purpose=folder）；同名 40900「空间名称已存在」；名称 1..128 字（超出 42200「name 长度必须为 1..128」），UI 另限 20 字 |
| 重命名文件夹 | PUT `/spaces/{id}` | `{"name":"新名"}` | 同名 40900；需要 x 权限 |
| 删除文件夹 | DELETE `/spaces/{id}` | | 「删除成功」，整个文件夹（含内容）进回收站；需要 x 权限 |
| 移动 / 复制文件夹 | 见第 7 节（`space_ids` 字段） | | 不能移到自身或子文件夹 |

新建落点规则：
- 右键「新建文件夹」→ `parent_id` = 当前所在空间。
- 左侧「我的文件」旁「新建」→ `parent_id` = 个人根空间（与当前位置无关）。
- 在项目空间里右键新建 → 落在项目空间。
- 被共享人（rw）在别人的文件夹里新建子文件夹，子文件夹所有者仍是文件夹主人。

---

## 6. 文件：新建、导入、上传

### 6.1 新建文档

1. 右键 → 新建文档 › 选类型 → 打开空白编辑器（`cloud-doc` 窗口），**此时还没有文件**。
2. 编辑后 Ctrl+S 或点「保存」→ 弹窗「保存 / 存储为」，默认名 `New Document.<ext>`，不写扩展名会自动补全。
3. 保存 → POST `/productions/upload`（写入当前目录），提示「已保存」。

编辑器形态：

| 类型 | 编辑器 |
|---|---|
| .txt | 代码编辑器（行号） |
| .md | 富文本 / 源码 双模式，显示字数 |
| .docx / .xlsx / .pptx | 内置在线 Office（完整功能区）；docx 多一个「转为合议文档」 |
| .hydoc（合议文档） | 先选模板：空白文档、合同审阅 等 |

编辑器右上：预览（眼睛）、保存、另存为。

### 6.2 导入 / 上传

流程（前端实际顺序）：

1. POST `/productions/name-conflicts` `{"space_id":"…","file_names":["a.md","b.png"]}` → `data.conflicts[{file_name,production_id,existing_name,file_size,updated_at}]`。
2. 有冲突时弹窗「已存在同名文件 · 此位置已包含名为「a.md」的文件，要如何处理？· 覆盖后原文件会移入回收站，可随时恢复；保留两者会把新文件自动重命名。」按钮：取消 / 保留两者 / 覆盖。
3. 上传：
   - 小文件：POST `/productions/upload`（multipart `file` + `space_id`）→ `{production_id,space_id,production_type,object_key,content_revision,…}`，消息「文件上传成功」。
   - 大文件：POST `/productions/multipart/init` → POST `/productions/multipart/{uploadId}/upload`（分片，可多次）。右上角浮层「上传中… 75% · 文件名 · 第 1/1 个」。210MB 实测成功，无大小上限提示。
4. 结果：保留两者 → 新文件自动命名 `a (1).md`；覆盖 → 新文件 `version=2`，旧文件进回收站。

规则：
- 支持一次多选导入（input `multiple`）；不支持导入文件夹。
- 0 字节文件前端跳过：「已跳过 1 个空文件，无法上传」；接口直接传空文件 40000「文件为空，无法上传」。
- 直接调 `/productions/upload` 不会查重，会生成同名文件；需要去重请先调 name-conflicts。
- 小文件上传完成没有成功提示，以列表刷新为准。

---

## 7. 重命名、复制、剪切、移动、另存、拖拽

| 操作 | 接口 | 请求 | 返回 / 规则 |
|---|---|---|---|
| 重命名文件 | PATCH `/productions/{id}` | `{"file_name":"新名.txt"}` | 「已重命名」；同目录同名 40900「当前位置已存在同名文件，请换一个名称」；改扩展名 / 去掉扩展名不提示，图标仍按原类型；弹窗打开时自动选中不含扩展名的部分 |
| 复制（写剪贴板） | POST `/clipboard/items` | `{"item_category":"file","file_ref_list":[{name,mime,space_id,production_id,object_key,kind:"production"}]}` | 「已复制 N 项」；OS 级剪贴板，可跨窗口粘贴 |
| 粘贴（复制来的） | POST `/productions/copy` | `{"production_ids":["2482"],"space_ids":[],"target_space_id":"13414"}` | 「已将 1 项复制到「X」」；与目标里同名时自动命名 `xxx (copy).txt` |
| 剪切 | 仅前端记录（无请求） | | 「已剪切 1 项，选择目标文件夹后粘贴」；被剪切项无视觉标识 |
| 粘贴（剪切来的） | POST `/productions/move` | `{"production_ids":["2502"],"space_ids":[],"target_space_id":"13413"}` | 「已将 1 项移动到「X」」 |
| 移动至… | POST `/productions/move` | 同上 | 「已将 1 个项目移动到「X」」 |
| 另存至… | POST `/productions/copy` | 同上 | 「已将 1 个项目另存到「X」」 |
| 拖拽到文件夹 | POST `/productions/move` | 同上 | 同移动 |
| 移动 / 复制文件夹 | 同上，放 `space_ids` | `{"production_ids":[],"space_ids":["13414"],"target_space_id":"…"}` | 移到自身 40300「不能将文件夹移动到自身」；移到子文件夹 40300「不能将文件夹移动到自身或其子文件夹」（UI 提示「移动失败，请检查目标文件夹权限后重试」） |

「移动至… / 另存至…」目标选择器：分类页签 全部 / 组织空间 / 项目空间 / 群聊共享空间 / AI 同事空间 / 我的空间 / 与我共享；搜索框「输入空间名称搜索」；只列可写空间（无可写时「该分类下暂无可写入的空间」）；底部「已选择：X / 尚未选择目标空间」，未选时「移动」禁用，选自身也不能确认。

注意：移动到已有同名文件的目录**不做冲突检查**，会产生同名文件。

---

## 8. 删除与回收站

| 操作 | 接口 | 请求 | 返回 / 规则 |
|---|---|---|---|
| 删除文件 | DELETE `/productions/{id}` | | 「产出已删除」，事件 `production.deleted`，进回收站 |
| 删除文件夹 | DELETE `/spaces/{id}` | | 「删除成功」 |
| 批量删除（多选） | POST `/spaces/batch-delete` | `{"items":[{"item_type":"production","item_id":"2489"},{"item_type":"space","item_id":"13424"}]}` | UI 确认「要将 3 个项目移到回收站吗？」；单个删除无确认 |
| 回收站列表 | GET `/trash?page=1&page_size=50` | | `list[{id,category:"file"\|"space",name,file_size,deleted_at}]` |
| 恢复文件 | POST `/productions/{id}/restore` | | 「产出已恢复」，`file_name` 可能被改名；UI 确认「确定恢复所选项目？」 |
| 恢复文件夹 | POST `/spaces/{id}/restore` | | 连同内容一起恢复 |
| 彻底删除文件 | DELETE `/productions/{id}/purge` | | 「已物理删除」；UI 确认「彻底删除后不可恢复，确定继续？」 |
| 彻底删除文件夹 | DELETE `/spaces/{id}/purge` | | |
| 清空回收站 | 回收站窗口右上「清空回收站」按钮 | | 确认「彻底删除 N 个项目？此操作不可恢复。」 |

规则：
- 回收站是**按删除人**归属的：被共享人删除别人文件夹里的文件，文件进被共享人自己的回收站，由他恢复；所有者回收站看不到。
- 恢复时目标位置已有同名文件 → 自动改名 `xxx (1).ext`。
- 恢复一个文件，而它所在的文件夹仍在回收站：接口返回成功，文件回到该文件夹里，但文件夹本身不可见，所以界面上找不到。需要先恢复父文件夹。
- 回收站支持搜索、多选。
- 解散群聊、上传覆盖，也会把对应空间 / 旧文件移入回收站。

---

## 9. 打开、预览、编辑、下载、默认应用

- 双击 / 「打开」：md、txt、csv 等文本 → `cloud-doc`；docx/xlsx/pptx → 在线 Office；图片 → 图片查看器（缩放、旋转、下载）；无法识别的格式（如 .bin）无任何反应。
- 「在新窗口打开」（文件夹）：再开一个 `space` 窗口定位到该目录。
- 下载：前端生成 blob 下载，保留原文件名。
- 读取文件内容（给 Agent）：POST `/files/read` `{"production_id":"…"}`；无权 40300「无权读取该文件」。
- 元数据：GET `/spaces/{space_id}/objects/{object_key}/metadata`；无权 40300。
- 单个文件详情：GET `/productions/{id}`。
- 外部群入站媒体：GET `/spaces/{id}/objects/space/{id}/connector/feishu_media/…/download`。
- 编辑并保存：编辑器「保存」→ 弹「存储为」→ POST `/productions/upload` 生成新文件（不是改原文件；非所有者另存会生成同名副本）。
- 打开方式 › 设置默认应用…：跳到「系统设置 → 默认应用」，按扩展名或 MIME 为「打开 / 编辑 / 预览」分别指定默认应用，有「跟随系统默认 / 恢复系统默认 / 保存默认应用」；只保存偏好，不授予新权限。
- 打开方式 › 在应用中心查找…：跳应用中心。

---

## 10. 显示简介（属性）与标签

「显示简介」打开 `property` 窗口：

| 区块 | 文件 | 文件夹 |
|---|---|---|
| 基本信息 | 名称、MIME 类型、内容类型、大小、更新时间、上传者、访问来源（本人上传 / 共享…） | 所有者、类型、访问权限来源（你是所有者…）、我的权限（查看 / 编辑 / 管理）、创建时间、更新时间 |
| 共享权限 | 表格：名称 / 规则（允许访问 / 拒绝访问）/ 权限（只读 / 读写 / 管理），下方「＋」添加、「−」移除选中项 | 同左 |
| 标签 | 标签 chip（可 ×）、输入框「输入标签名」+「添加」 | 同左 |
| 统计 | — | 引用、被引用、成员、标签 |

标签接口：

| 操作 | 接口 | 请求 | 返回 |
|---|---|---|---|
| 添加 | POST `/tag-bindings/production/{id}` | `{"tag_names":["PW标签1"]}` | 「标签已添加」，返回当前全部标签 `[{tag_id,tag_name,category:"general",color,grade,source:"manual"}]` |
| 删除 | DELETE `/tag-bindings/production/{id}/{tag_id}` | | 「标签已删除」 |

规则：标签名一律转小写（PW标签1 → pw标签1）；重复添加自动合并；可用于列表筛选（`tag=` 参数）。文件夹标签接口推测为 `/tag-bindings/space/{id}`（未验证）。

---

## 11. 共享与权限

### 11.1 入口
- 右键 → 分享... › 用户 / 组 / 智能体：弹窗「添加允许访问用户 / 组 / 智能体」。
- 右键 → 分享... › 管理共享，或「显示简介」里的「＋」：同一弹窗，可选规则。

弹窗字段：访问规则（允许访问 / 拒绝访问）、主体类型（用户 / 组 / 智能体）、访问对象（搜索）、权限（查看 必选 / 编辑 / 管理；拒绝访问时无权限项）。按钮「添加允许访问」/「添加拒绝访问」，未选对象时禁用。

可选对象：
- 用户：同企业用户，搜名字或账号（`@u…`）；跨企业搜不到。
- 组：自己所在的部门（如「部门-Zleap部门」）和群聊（「群聊-PW三类测试群」…）。
- 智能体：自己的 AI 同事。

### 11.2 接口

| 操作 | 接口 | 请求 | 返回 |
|---|---|---|---|
| 允许（文件夹） | PUT `/spaces/{id}/whitelist` | `{"subject_type":"user","subject_id":"1791","perm_mask":"rw"}` | 「允许访问设置成功」，`{id,target_type:"space",target_id,subject_type,subject_id,perm_mask}` |
| 允许（文件） | PUT `/resources/production/{id}/whitelist` | 同上，perm_mask `r`/`rw`/`rwx` | |
| 拒绝（文件） | PUT `/resources/production/{id}/blacklist` | `{"subject_type":"user","subject_id":"1791"}` | 「拒绝访问设置成功」 |
| 拒绝（文件夹） | PUT `/spaces/{id}/blacklist`（推测，同构） | | |
| 撤销允许 | DELETE `/spaces/{id}/whitelist/user/{uid}`、DELETE `/resources/production/{id}/whitelist/user/{uid}` | | 「移除成功」，事件 `permission.changed` |
| 撤销拒绝 | DELETE `/resources/production/{id}/blacklist/user/{uid}` | | |
| 与我共享列表 | GET `/spaces/shared-entries?page=1&page_size=100` | | `list[{entry_type:"space"\|"production",entry_kind:"organization"…,space:{…}}]` |

被授权人收到通知：「你被加入白名单 · 你已被加入「X」的白名单（读写权限）」（单个文件时显示为「目标资源」）。

### 11.3 实测权限矩阵（被共享人视角）

| 操作 | 只读 r | 读写 rw | 管理 rwx / 所有者 |
|---|---|---|---|
| 在「与我共享」看到、列出内容 | ✓ | ✓ | ✓ |
| 读取文件内容 | ✓ | ✓ | ✓ |
| 新建子文件夹 / 导入 | ✗ 40300 action=w | ✓ | ✓ |
| 重命名文件 | ✗「无权重命名该文件」 | ✓ | ✓ |
| 删除文件 | ✗「无权删除该产出」 | ✓（进自己回收站） | ✓ |
| 重命名 / 删除 / 再分享文件夹本身 | ✗ | ✗ 40300 action=x | ✓ |
| 菜单「分享」「转移所有权」 | 无 | 无 | 有 |
| 被拒绝的单个文件 | 列表中不出现，读取 40300 | 同左 | — |
| 无任何授权的他人空间 | 列表接口返回空数组，详情 / 内容 40300 | | |

撤销后立即生效；之前对单个文件的授权不受文件夹撤销影响。

---

## 12. 转移所有权

- 入口：文件夹右键「转移所有权...」→ 弹窗「搜索目标用户」→ 确定。
- 接口：POST `/spaces/{id}/transfer` `{"new_owner_id":"1791"}` → 返回空间对象，`owner_id` 变为新主人，`parent_id` 变为新主人的个人根空间。
- 生效后：文件夹从原主人「我的文件」消失，出现在新主人「我的文件」；原主人访问 40300。
- 注意：无二次确认、不可撤回、新主人不收通知；Agent 执行前务必让用户确认。
- 只对文件夹提供；文件没有此菜单。

---

## 13. 搜索、筛选、排序、视图

| 功能 | 接口 / 行为 |
|---|---|
| 当前入口搜索 | GET `/productions?page=1&page_size=100&sort_by=time\|size&sort_order=desc&include_content_metadata=true&space_id=<id>&keyword=<词>` |
| 我的空间 / 全部可访问空间 | GET `/search/stream?scope=my_space\|all_spaces&keyword=<词>&max_depth=10&max_results=1000`（流式），结果显示完整路径「X的空间/文件夹/文件名」 |
| 匹配规则 | 不区分大小写；文件名和文件内容都会匹配（AI 日记因内容含关键词被搜出） |
| 类型筛选 | 全部、文档、音频、图片、表格、视频、引用 |
| 标签筛选 | 输入标签名回车；请求带 `&tag=<标签>`（空间列表也带） |
| 排序 | 列表视图「大小」「修改时间」列头可点 |
| 视图 | 图标视图 / 列表视图（radiogroup「视图模式」） |
| 重新载入 | 空白处右键「重新载入」 |

注意：标签筛选只在搜索筛选栏可见时能清除。清空搜索词后筛选栏隐藏，但标签条件仍生效，所有目录显示「暂无文件」。恢复办法：重新输入任意搜索词让筛选栏出现，清掉标签。Agent 直接调接口时不要遗留 `tag` 参数。

---

## 14. 其他入口

| 入口 | 接口 | 说明 |
|---|---|---|
| 最近使用 | GET `/file-center/files?recent_basis=accessed&page=1&page_size=20` | 按访问时间，列表显示所在文件夹 |
| 项目文件 | GET `/spaces/paged?page=1&page_size=100&source=all&space_kinds=project` | 列出参与的项目空间（名称 / 所属），无项目时「暂时没有可访问的项目」；进入后可新建、导入 |
| 与我共享 | GET `/spaces/shared-entries?page=1&page_size=100` | 组织空间、群聊共享空间、AI 同事空间、他人共享的文件夹 / 文件；底部「我的权限」 |
| 本地文件 | 浏览器 File System Access | 「选择本地文件夹」后列出内容；桌面版可浏览整台电脑，网页版需手动授权目录；不上传服务器 |
| 回收站 | 见第 8 节 | 独立 `trash` 窗口 |
| 数据源接入 | 见第 16 节 | |

---

## 15. 知识库同步

| 操作 | 接口 | 返回 |
|---|---|---|
| 同步知识库（右键） | POST `/productions/{id}/sync-knowledge` `{"sync_to_knowledge_flag":true}` | 「已同步到知识库」，`{task_id,instance_id,knowledge_asset_id}`，事件 `task.update(queued)` |
| 任务详情 | GET `/tasks/{task_id}` | `task_type:"knowledge"`，名称「SAG 收录：文件名」 |
| 执行实例 | GET `/tasks/{task_id}/instances` | `status`（queued/running/failed/succeeded）、`progress`、`error_msg`、`retry_count/max_retry(3)` |
| 文件状态 | GET `/productions/{id}` | `knowledge_sync_status`：未同步 / syncing / failed / synced |
| 在知识库中查看 | POST `/knowledge/events/list` `{"production_id":"…","page":1,"page_size":100}` | 打开 `knowledge-search` 窗口（收录动态 / 资料 / 检索） |

实测 2026-11-17：同步失败，`error_msg`「内容分析服务暂时不可用，请稍后重试」；界面只显示「同步失败」，无原因、无重试。Agent 应查 `/tasks/{id}/instances` 获取原因。文件夹也有「同步知识库」菜单（接口推测为空间维度，未验证）。

---

## 16. 数据源接入

- 左侧「数据源接入」：页签「我的数据源 / 数据源广场」，筛选「全部渠道」。
- 数据源广场渠道（2026-11-17）：API接入、RSS、GitHub、GitLab、Gitee、飞书机器人、企业微信消息、SaleSmartly、飞书 CLI 消息、飞书云文档 CLI、钉钉 CLI 消息、钉钉云文档 CLI、腾讯文档、腾讯乐享、腾讯微云、滴答清单、腾讯设计 Ardot、微信对话。
- 连接流程：渠道卡片 → 连接这个渠道 → 授权（扫码 / 设备码）→ 选采集资源 → 更多设置（名称、输出空间、Cron 预设、自动同步知识库）→ 完成连接。采集结果按周期写入「输出空间」。
- 关键接口：POST `/connector-cli-auth/{tool_key}/start`、GET `/connector-cli-auth/{tool_key}/status?auth_flow_id=`、POST `/connector-configs`、GET `/connector-configs?tool_key=`、POST `/connector-configs/{id}/disable {"disabled":true|false}`、DELETE `/connector-configs/{id}`；企微 POST `/connector-qr/wecom_cli_chat/start`。
- 「我的数据源」空状态文案提到的「新建数据源」按钮不存在，入口在「数据源广场」。
- 外部群聊的绑定与收发详见《消息App功能逻辑与接口调用手册》第 10 节。

---

## 17. 与其他模块的联动

| 场景 | 文件夹侧表现 |
|---|---|
| 聊天发附件 | 文件写入会话空间（群聊共享空间），会话内「查找聊天内容 → 文件」能看到 |
| 解散群聊 | 群聊空间移入回收站 |
| 新建项目 | 自动建项目空间，「项目文件」可见；在项目空间右键新建正确落在项目空间 |
| 删除项目 | 可勾选「保留项目空间（归档）」；`DELETE /projects/{id}?keep_space=false&keep_group=false` 连空间一起删 |
| 外部群绑定 | 生成归档空间；解绑 / 删数据源后归档保留 |
| AI 单聊「引用」 | 引用面板按空间层级浏览，可引用文件（`kind:"file"`）或整个文件夹（`kind:"space"`），AI 读取内容；文件被删后 AI 会提示在回收站并提议恢复 |
| AI 操作文件夹 | 超级助手能列出文件、新建文件夹、删除文件夹（移入回收站，说明「可恢复」） |
| 桌面右键 | 也有「新建文档 ›」，文件落在 Desktop 空间 |
| 头像 | POST `/resource-files/upload?space_id=&owner_type=&owner_id=&resource_type=avatar`、POST `/resource-files/avatars/agent/{id}`、GET `/resource-files/subjects?owner_type=agent&ids=` |
| 桌面布局 | GET `/desktop`（Desktop 空间里的 `.desktop-layout.json`） |

---

## 18. 错误码字典

| code | message | 场景 |
|---|---|---|
| 0 | success / 文件上传成功 / 已重命名 / 文件已复制 / 文件已移动 / 产出已删除 / 产出已恢复 / 已物理删除 / 删除成功 / 移除成功 / 标签已添加 / 标签已删除 / 已同步到知识库 | |
| 40000 | 文件为空，无法上传 | 上传 0 字节 |
| 40100 | 缺少认证凭据 | token 缺失 / 失效 |
| 40300 | 无权限访问该空间: space_id=… action=r / w / x | 读 / 写 / 管理权限不足 |
| 40300 | 无权读取该文件 | 读文件内容、元数据 |
| 40300 | 无权重命名该文件 | |
| 40300 | 无权删除该产出 | |
| 40300 | 不能将文件夹移动到自身 / 不能将文件夹移动到自身或其子文件夹 | |
| 40400 | 桌面空间不存在（§5.4.1…） | 管理员新建账号的 GET /desktop |
| 40900 | 空间名称已存在 | 新建 / 重命名文件夹重名 |
| 40900 | 当前位置已存在同名文件，请换一个名称 | 文件重命名重名 |
| 42200 | name 长度必须为 1..128 | 文件夹名超长 |
| 404 | `{"detail":"Not Found"}` | 接口路径不存在 |

---

## 19. 已知行为与注意事项（影响调用结果）

1. 名称不唯一：移动、直接 upload 都可能产生同名文件，一律用 id 操作。
2. 恢复文件前先确认父文件夹不在回收站，否则恢复后不可见。
3. 被共享人的删除进入被共享人自己的回收站。
4. 转移所有权不可逆、无确认、无通知。
5. 标签筛选可能被「隐形保留」，调用列表接口时确认没有多余的 `tag` 参数。
6. 知识库同步可能失败，要查任务实例的 `error_msg`。
7. 标签名会被转小写。
8. `file_url` 是内网 http 地址，外部不可直接访问。
9. 文件夹名 UI 限 20 字，接口允许 128 字；纯空格、`/\:*?"<>|`、`..` 接口都能建成功。
10. 改扩展名不提示，也不会改 mime_type / 文件类型图标。
11. 双击未知格式无反应；需要时走「下载」或 `/files/read`。

---

## 20. Agent Playbook

前置：拿到 `AUTH`；个人根空间 id 通过 GET `/spaces` 找 `purpose=root && anchor_type=account`。

### P1 在指定位置新建文件夹
1. 确定 `parent_id`（个人根、某文件夹或项目空间）。
2. POST `/spaces {"name","parent_id"}`；40900 时换名或复用现有（GET `/spaces?parent_id=` 查找同名）。

### P2 上传文件（带查重）
1. POST `/productions/name-conflicts {"space_id","file_names":[…]}`。
2. 无冲突 → `upload()`；有冲突 → 按用户意图：保留两者（自己改名后上传，或交给前端逻辑）/ 覆盖（先 DELETE 旧文件再上传，或走 UI 覆盖）/ 放弃。
3. 大文件（数十 MB 以上）走 `/productions/multipart/init` + 分片（推测参数与前端一致，未单独验证请求体）。

### P3 读取 / 汇总文件内容
1. GET `/productions?space_id=…&page_size=100` 或 `/search/stream?scope=my_space&keyword=` 定位。
2. POST `/files/read {"production_id"}` 获取内容；40300 说明无权。

### P4 重命名 / 移动 / 复制
- 重命名文件：PATCH `/productions/{id} {"file_name"}`；文件夹：PUT `/spaces/{id} {"name"}`。
- 移动：先查目标目录有无同名（GET `/productions?space_id=目标`），再 POST `/productions/move {"production_ids","space_ids","target_space_id"}`。
- 复制：POST `/productions/copy`（同参数）。

### P5 删除与恢复
- 删除：单个 DELETE `/productions/{id}` 或 `/spaces/{id}`；多个 POST `/spaces/batch-delete`。
- 恢复：GET `/trash` 找到 id → 先恢复父文件夹（POST `/spaces/{id}/restore`）→ 再恢复文件（POST `/productions/{id}/restore`），读返回的 `file_name`（可能被改名）。
- 彻底删除只在用户明确要求时执行：DELETE `.../purge`。

### P6 共享给同事
1. 查同事 user_id（通讯录或 `/contacts/discover?keyword=`）。
2. 文件夹：PUT `/spaces/{id}/whitelist {"subject_type":"user","subject_id","perm_mask":"r"|"rw"|"rwx"}`；文件：PUT `/resources/production/{id}/whitelist`。
3. 需要排除某个文件：PUT `/resources/production/{id}/blacklist`。
4. 撤销：DELETE `.../whitelist/user/{uid}`。

### P7 打标签与按标签找文件
- POST `/tag-bindings/production/{id} {"tag_names":[…]}`；查找：GET `/productions?space_id=…&tag=<小写标签>`。

### P8 同步到知识库
- POST `/productions/{id}/sync-knowledge {"sync_to_knowledge_flag":true}` → 轮询 GET `/tasks/{task_id}/instances` 直到 succeeded / failed，失败把 `error_msg` 告诉用户。

### P9 转移所有权（需用户确认）
- 明确告知「不可撤回、你将失去访问」→ 用户确认后 POST `/spaces/{id}/transfer {"new_owner_id"}`。

---

## 21. 附录：UI 自动化要点

- 窗口：`.ds-window[data-app-id="space"]`（多开时用 `data-window-id` 区分）；属性 `property`、回收站 `trash`、编辑器 `cloud-doc`、知识库 `knowledge-search`、系统设置 `system`。
- 文件 / 文件夹条目没有稳定 role，定位方式：在窗口内找 `innerText === 名称` 的叶子节点，用其 boundingRect 中心点做 `mouse.click / dblclick / click({button:'right'})`。
- 子菜单（新建文档 ›、分享... ›、打开方式 ›）需先把鼠标移到父菜单项上再点子项。
- 分享弹窗的「访问对象」是 antd 多选 Select：点击后键入关键字，等 1.5 秒，按 Enter 选第一个，再点弹窗标题收起下拉。
- 导入文件：右键「导入文件」会触发 file chooser；自动化用 `.ds-window[data-app-id="space"] input[type=file]` + `setInputFiles`（同一窗口有两个 input）。
- 新手引导（driver.js）浮层会挡住点击，先移除 `.driver-overlay` 并去掉 body 的 `driver-active`。
- 列表视图与图标视图 DOM 不同，切换后需重新定位。
- 部分弹窗关闭有动画，读 `.ant-modal-wrap` 时过滤 `display:none`。
