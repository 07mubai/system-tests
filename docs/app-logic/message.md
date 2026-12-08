> 仓库副本：已移除账号、密码及联系方式；实际账号请使用本地配置。

# zleap os-beta 消息 App 功能逻辑与接口调用手册

> 用途：给系统内 Agent 执行消息 App 相关操作时作为「功能逻辑 + 接口调用」依据。
> 来源：2026-11-06 ～ 2026-11-17 在 https://os-beta.zleap.com/ 的全部实测记录（含会话被压缩前的内容：3 段压缩摘要、主测试报告 T/W/V/B/E 系列、钉钉 T 系列、三/四/五类补测、两轮回归），以及从完整会话日志中提取的真实请求与响应。
> 所有接口、请求体、返回码都来自实测抓包；标「推测」的是未直接验证的。
> 环境会持续发版（测试期间前端从 main-CMwXYmJd.js 更新到 main-Bj1vrb3A.js），行为以当前版本为准，本手册标注了每条结论的验证日期。

---

## 目录

1. 环境、账号与组织
2. 通用约定（鉴权、调用方式、返回码、实时推送）
3. 权限与隔离规则总表
4. 通讯录、好友、关注、资料卡
5. 会话（列表、单聊、置顶、免打扰、删除、草稿、搜索）
6. 消息（发送、@、回复、附件、引用、转发、编辑、撤回、已读、分页、渲染）
7. 群聊与群管理（建群、成员、邀请模式、管理员、转让、退群、解散、项目群）
8. 会话里的 AI（回复模式、主 Agent、@AI、新话题、排队、取消、引用/技能、会话技能）
9. AI 同事、技能中心、SOUL 广场、配置模板
10. 外部群聊（数据源、授权、绑定、收发、解绑、停用、删除；飞书 / 钉钉 / 企微差异）
11. 消息 App 内的其他模块（任务、多维表格、待办、动态、通知、会议、设置、简易模式、桌面、便签）
12. 文件夹 app（空间与文件）
13. 错误码字典
14. 已知缺陷与当前状态
15. 推荐调用流程（Agent Playbook）
16. 附录 A：UI 自动化要点
17. 附录 B：飞书缺陷提交规范
18. 附录 C：会话时间线与用户决策记录
19. 附录 D：相关文件

---

## 1. 环境、账号与组织

### 1.1 环境

| 项 | 值 |
|---|---|
| 站点 | https://os-beta.zleap.com/ |
| API 前缀 | `https://os-beta.zleap.com/api/v1` |
| 实时推送 | `wss://os-beta.zleap.com/api/v1/realtime/ws?token=<JWT>` |
| 对象存储 | 文件/头像 `file_url` 目前是内网 `http://192.168.110.11:9000/zleap/...`（MinIO 预签名，见缺陷 B4） |
| 形态 | 桌面风格 OS：窗口 `.ds-window[data-app-id=...]`，底部 Dock，顶部状态栏 |

### 1.2 测试账号（密码统一 `[REDACTED]`）

| 角色 | 登录名 | user_id | 说明 |
|---|---|---|---|
| 超级管理员 | admin | — | 管所有企业；不能读会话内容 |
| Zleap 企业管理员 | [PHONE] | 1664 | 只管本企业 |
| Zleap 部门负责人 | [PHONE] | 1666 | |
| Zleap 部门成员A | [PHONE] | 1667 | 主测试账号 |
| Zleap 部门成员B | [PHONE] | 1673 | 第二账号 / 群主 |
| PW测试成员C | [EMAIL] | 1791 | 2026-11-13 管理员新建；首次登录需「跳过引导 → 进入工作台」 |
| Zleap_5703095 | — | 1681 | 同企业其他成员 |
| 星维互动管理员 | [PHONE] | — | 另一企业 |
| 星维互动负责人 | [PHONE] | — | |
| 星维互动成员A | [PHONE] | 1669 | 跨企业测试 |
| 星维互动成员B | [PHONE] | 1671 | |
| 游客A | [PHONE] | 1676 | 无企业 |
| 游客B | [PHONE] | — | |

### 1.3 组织与常用 ID

| 对象 | ID | 备注 |
|---|---|---|
| Zleap部门 | department 5 | 下级「工程组」department 8（陈予浠 1237、刘宇博 1680） |
| 成员B 个人空间 | space 12157 | |
| 成员B 的超级助手 | agent 1598「Zleap一级部门成员B的超级助手」 | 单聊会话 1997，空间 12161 |
| 成员A 的超级助手 | agent 1594 | |
| 测试群 | 1996「PW三类测试群」（群主B，成员 1666/1791/1681） | invite_mode=owner_admin |
| 测试群 | 1982「PW群管理-1112」（群主A，含 110 条分页消息、超级助手 1594） | |
| 游客群 | 1985「PW-二类-游客群」（群主B，游客A、星维成员A） | |
| 单聊 | 1742（A↔B）、1986（B↔星维成员A） | |
| 部门群 | 1668「Zleap部门群」 | 真实群，勿乱发 |

### 1.4 层级与隔离（产品定义）

- 超管管所有企业；企业管理员只管本企业。
- 企业与企业之间、游客与企业之间数据隔离。
- 跨企业 / 游客与企业成员之间的唯一沟通通道是「好友」：成为好友后可单聊、可拉同一个群。
- 已确认（2026-11-11）：企业管理员应位于顶级部门、天然有权限；重新入群可见全部历史；技能/模板跨企业可见、跨企业加好友等问题已记录待后期讨论。

---

## 2. 通用约定

### 2.1 鉴权

- 所有接口头部带 `authorization: Bearer <JWT>`。
- 页面内取 token 的可靠方法：监听页面发出的任意 `/api/v1/` 请求，读其 `authorization` 头（刷新页面或点开任一会话都会触发）。
- localStorage 里有 `zleap.auth.explicit-session.v1`、`zleap:auth-session-change.v1`，但不是 Bearer 本身。
- 未带或失效：HTTP 200 + `{"code":40100,"message":"缺少认证凭据"}`。

### 2.2 调用方式（推荐页面内 fetch）

```js
// 在已登录页面内执行，避免跨域与 DNS 问题
const api = async (method, path, body) => {
  const r = await fetch('/api/v1' + path, {
    method,
    headers: { authorization: AUTH, 'content-type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return r.json(); // { code, message, data, events? }
};
```

- 上传用 multipart（不要手动设 content-type）：`POST /productions/upload`，字段 `file` + `space_id`。
- 响应统一为 HTTP 200，业务结果看 `code`：`0` 成功；`4xxxx` 业务拒绝；`50000` 服务端异常；404 时是 `{"detail":"Not Found"}`（接口不存在）。
- 多数写接口返回 `events` 数组（如 `message.recalled`、`read_receipt.updated`、`role_changed`、`production.deleted`），可用来确认副作用。

### 2.3 实时推送

- 消息、已读、撤回、成员变更、角色变更都经 WebSocket 实时到达对端，无需刷新（V01、C3-09～11 验证）。
- 多端同时在线不互踢；已读、发送、撤回多端同步（2026-11-13）。

### 2.4 消息内容上限

- 编辑器最多 10000 字，超出提示「消息内容最多 10000 字，超出部分未输入」；接口实测 8000 字原样入库（W23）。

---

## 3. 权限与隔离规则总表

| 操作 | 群主 | 群管理员 | 普通成员 | 游客成员 | 非成员 | 依据 |
|---|---|---|---|---|---|---|
| 读群消息 | ✓ | ✓ | ✓ | ✓ | ✗ 40300「您不是该会话成员」（超管也不行） | T76/T79 |
| 发消息 | ✓ | ✓ | ✓ | ✓ | ✗ | V11 |
| 邀请成员（invite_mode=owner_admin） | ✓ | ✓ | ✗ 40300「仅群主或管理员可邀请成员」 | ✗ | — | C3-01 |
| 邀请成员（invite_mode=member） | ✓ | ✓ | ✓（直接入群，无审批） | 未测 | — | C3-02 |
| 移除普通成员 | ✓ | ✓ | ✗ 40300「仅群主或管理员可执行该操作」 | ✗ | — | C3-19a |
| 移除群主 | — | ✗ 40300「不能移除群主」 | ✗ | ✗ | — | C3-19a |
| 设 / 取消管理员 | ✓ | ✗ 40300「仅群主可执行该操作」 | ✗ | ✗ | — | C3-19 |
| 改群名 / 头像 / 公告 / 全员可邀请 | ✓ | ✓ | ✗ 40300 | ✗ | — | V12、C3-19a |
| 回复模式 / 主 Agent | ✓ | 未单独验证 | ✗（设置里看不到「谁来回答」） | ✗ | — | T41 |
| 解散群 | ✓ | ✗ 40300「仅群主可执行该操作」 | ✗ | ✗ | — | C3-19a |
| 退群 | ✗ 40900「群主不能退群，请转让群主或解散群聊」 | ✓ | ✓ | ✓ | — | W13 |
| 删除会话 | 仅单聊可删；群聊 40900「仅单聊支持删除（群聊请解散或退群）」 | | | | | W33 |
| 撤回消息 | 仅发送者本人；他人 40300「仅发送者本人可撤回消息」；无时限（48 小时前的仍可撤回） | | | | | V13、W20 |
| 清空聊天记录 | 只清自己视角，其他成员不受影响 | | | | | W12 |

建群 / 单聊的身份约束：

| 场景 | 结果 |
|---|---|
| 同企业、双方都已绑定部门 | 可单聊、可拉群 |
| 发起人未绑定部门且非好友 | 单聊 40300「您未绑定部门，且与对方不是好友，无法发起单聊」；拉群 40300「…无法拉入群聊」 |
| 跨企业、非好友 | 40300「对方「X」与您不在同一企业，且你们不是好友，无法拉入群聊」 |
| 跨企业 / 游客、已是好友 | 可单聊、可拉群（V08、V09） |
| 管理员整体选部门建群 | `member_dept_ids:["5"]` 成功，含下级部门成员（B3 已修复，2026-11-13） |

外部群聊 / 数据源：只能管理自己的连接器配置和外部群（40300「只能管理自己的连接器配置」「只能解绑自己拥有的外部群聊」）；同企业其他成员看不到他人的数据源和外部群。

---

## 4. 通讯录、好友、关注、资料卡

### 4.1 功能逻辑

- 通讯录分区：企业成员（组织树 + 面包屑，负责人带标签）、AI 同事、群聊、项目群聊、关注 / 关注我的人、我的朋友、新的朋友（好友申请）。
- 游客没有「企业成员」入口，只有 AI 同事 / 群聊 / 关注 / 朋友（T08）。
- 超管通讯录能看到所有企业的组织树（T78）；部门负责人看到的部门人数比成员少 1（口径待确认）。
- 好友流程：搜手机号 → 发申请 → 对方在「新的朋友 · 待处理」接受 → 双方进入好友列表；可撤销申请、可删除好友（删除有确认框）。
- 跨企业可以加好友（产品有意保留的跨企业通道，待后期讨论）。
- 查看好友申请后，通讯录角标会清零（fddecdb8 已修复）。
- 点头像弹出资料卡：名字、部门、「发消息」「关注 / 取关」、个人资料（部门）、「分享应用给他」「他安装的应用」。资料卡「发消息」会直接建 / 打开单聊（C4-19）。

### 4.2 接口

| 用途 | 方法与路径 | 请求 / 参数 | 返回 / 说明 |
|---|---|---|---|
| 搜人 | GET `/contacts/discover?keyword=<手机号>` | | 返回用户对象，含 `is_friend` |
| 发好友申请 | POST `/friend-requests` | 目标用户（字段名未抓到，推测 `{target_user_id}`） | code=0 |
| 撤销申请 | DELETE `/friend-requests/{id}` | | code=0 |
| 接受申请 | 「新的朋友」里点接受（接口未单独抓取） | | 接受后 discover 的 `is_friend` 变 true |
| 删除好友 | DELETE `/friends/user/{user_id}` | | `removed:true` |
| 关注 | POST `/contacts/follow` | | code=0，按钮变「取关」；双方「我的关注 / 关注我的人」同步 |
| 当前用户 | GET `/auth/me` | | `nickname`、id 等 |
| 部门成员 | GET `/departments/{id}/members` | | |
| 调整部门成员（管理员） | POST `/departments/{id}/members` | `{"add_user_ids":["1667"],"remove_user_ids":[]}` | 「成员调整完成 / 部门成员已更新」 |
| 部门预设应用 | GET `/departments/{id}/apps` | | 下级部门继承上级（department_id 显示来源部门） |

### 4.3 已知问题

- V-2：发出好友申请后「添加好友」弹窗不自动关闭（低，已提交）。
- B2：组织树里成员卡片定位越界（人工未复现，未提交）。

---

## 5. 会话

### 5.1 会话列表

- GET `/conversations?page_size=100`（也见 `?limit=60`）→ `data` 是数组。字段要点：

| 字段 | 含义 |
|---|---|
| `id`、`name`、`conversation_type` | `single` / `group` |
| `conversation_source` | `single`、`normal_group`、`bitable_tasks`（任务助手）、项目群、外部群（飞书/钉钉/企微） |
| `peer_type`、`peer_id` | 单聊对端（`user` / `agent`） |
| `owner_id`、`owner_type` | 群主 |
| `invite_mode` | `owner_admin` / `member` |
| `reply_mode`、`leader_agent_id` | AI 回复模式、主 Agent |
| `muted_flag`、`flagged_flag`、`important_flag`、`folded_flag` | 免打扰、置顶/标记、重要、折叠 |
| `unread_count`、`unread_flag` | 未读 |
| `last_message_*` | 最后一条摘要、发送人、`last_message_mention_me` |
| `space_id` | 会话空间（附件存放处） |
| `receipt_flag`、`peer_read_message_id` | 已读回执相关 |

- 注意：`last_message_mention_me` 只看最后一条消息，被 @ 后再来普通消息就变回 false（已提交 67e4ea97）。
- 偶发：首次请求偶尔返回 0 条，随后恢复（V15，观察项）。拿到空列表时应重试一次再下结论。

### 5.2 列表 UI 规则

- 四个筛选页签：全部 / 未读 / AI 同事 / 群聊；顶部「搜索会话」按名称过滤并高亮（W04）。
- 草稿：输入未发送时，列表预览显示铅笔图标 + 草稿内容；切换会话、刷新页面后草稿都保留（C4-11）。
- 会话列表项没有右键菜单、没有悬停菜单（C4-17），所以界面上无法删除单聊、标记未读、折叠。
- 未读角标：群里有人 @ 我时只显示数字，没有「[有人@我]」标记（缺陷 67e4ea97）。
- 免打扰会话的角标为灰色，不计入侧栏「消息」红点。

### 5.3 单聊

| 用途 | 方法与路径 | 请求体 | 说明 |
|---|---|---|---|
| 建 / 打开单聊 | POST `/conversations` | `{"conversation_type":"single","member_type":"user","member_id":"1669"}` | 已存在则返回原会话；用 `{peer_type,peer_id}` 写法会报 42200「body.conversation_type 缺少必填字段」 |
| 删除单聊 | DELETE `/conversations/{id}` | | 「会话已删除」，事件 `change_type=left`；群聊会 40900 |

单聊会话面板（打开会话面板）：只有「免打扰、置顶聊天、清空聊天记录」（C4-16）；没有删除会话、拉人建群入口。

### 5.4 会话设置类接口

| 用途 | 方法与路径 | 请求体 | 返回 |
|---|---|---|---|
| 免打扰 | PUT `/conversations/{id}/mute` | `{"muted":true}` / `{"muted":false}` | `muted_flag` 1/0 |
| 置顶 / 标记 | PUT `/conversations/{id}/flag` | `{"flagged":true}` | `flagged_flag:1`，列表置顶并显示小旗子 |
| 标为已读 | POST `/conversations/{id}/read` | 无 | 进入会话时前端自动调用 |
| 清空聊天记录 | POST `/conversations/{id}/clear` | 无 | `cleared_at`、`cleared_message_id`；只影响当前账号；事件里带 `read_receipt.updated` |

免打扰效果（C3-07）：角标变灰、侧栏红点不计入、不产生通知（包括被 @ 也不通知），与开关文案「只保留红点，不弹通知」一致。

### 5.5 会话内搜索

- 入口：会话头部放大镜 →「查找聊天内容」，两个页签「消息 / 文件」。
- 消息：GET `/conversations/{id}/messages/search?limit=20&keyword=<词>`（参数名必须是 `keyword`，用 `q` 会 42200「keyword 必填」）。
  - 关键字高亮；点结果滚到原消息并闪烁高亮（class `focus-message-highlight`）。
  - 已撤回消息搜不到；`%`、`_` 不当通配符；无结果提示「未找到相关消息」。
- 文件：列出会话里所有文件（含他人另存的副本），可按文件名过滤，点击进入预览。

---

## 6. 消息

### 6.1 拉取消息

GET `/conversations/{id}/messages?limit=100&direction=older&mark_read=true&include_timeline=false[&cursor=<base64>]`

- `cursor` 是 base64 的 `{"created_at":<毫秒>,"message_id":<id>}`，向上翻页时带上；在 110 条的群里验证过拼接不重不漏（W25）。
- `mark_read=true` 会同时标已读。
- 返回 `data.list[]`，消息字段要点：

| 字段 | 说明 |
|---|---|
| `message_id`、`client_msg_id` | |
| `message_type` | `text`、`rich_text`、`image`、`file`、`system`、外部群各类 |
| `content` | 文本（系统消息如「Zleap部门成员B 创建了群聊」「PW测试成员C 已被设为管理员」「用户开启了新话题」） |
| `sender_id`、`sender_name`、`sender_type` | `user` / `agent` / `system`；外部群还有 `sender_linked_user_id` |
| `mention_user_ids` | 对象数组，见 6.3 |
| `reply_to_message_id` | 引用回复 |
| `attachments[]` | `object_key`、`file_name`、`file_size`、`mime_type`、`file_url`、`content_revision`、`duration_ms`、宽高 |
| `references[]` | 引用的空间文件 / 文件夹（AI 会话），见 8.7 |
| `citations[]` | AI 回复引用来源 |
| `reactions[]` | 表情回复 |
| `edited_flag`、`edited_at`、`content_revision` | 编辑 |
| `deleted_at`、`entity_status` | 撤回 / 删除 |
| `read_count`、`receipt_flag` | 已读（目前恒为空，见 V-1） |
| `send_status`、`send_error`、`send_task_id` | 外部群出站状态（`retrying`、`cancelled` 等） |
| `turn_id`、`turn_duration_ms`、`timeline` | AI 回合 |
| `space_id` | |

### 6.2 发送消息

POST `/conversations/{id}/messages`

```json
{
  "content": "文本内容",
  "message_type": "text",
  "client_msg_id": "c_<uuid>",
  "mention_user_ids": [{"id":"1673","name":"Zleap部门成员B","type":"user"}],
  "reply_to_message_id": "572722",
  "attachments": [{"object_key":"space/13389/document/20261116/xxx_a.txt","file_name":"a.txt","message_type":"file","mime_type":"text/plain","file_size":43,"width":null,"height":null}],
  "object_key": "space/13389/document/20261116/xxx_a.txt",
  "references": [{"kind":"file","space_id":"12157","object_key":"space/12157/document/...md","name":"a.md"}]
}
```

- `text` 消息必须有 `content`，只带 references 会 40900「text 消息必须携带内容」。
- 发送 Enter；换行 Shift+Enter。
- 断网时前端仍把气泡显示成已发送，恢复后补发入库，没有失败态（W-5，已提交）。

### 6.3 @ 提及

- 输入 `@` 弹出候选：@所有人、群成员、群内 AI；按中文 / 英文前缀过滤，不支持拼音（T35）。
- `mention_user_ids` 必须是对象数组；传字符串数组 42200「body.mention_user_ids.0 必须是对象」。

| type | 示例 |
|---|---|
| user | `{"id":"1673","name":"Zleap部门成员B","type":"user"}` |
| agent | `{"id":"1594","type":"agent"}` |
| all | `{"name":"所有人","type":"all"}` |
| external（外部群成员） | `{"type":"external","id":"open_id:ou_xxx"}` |

- 被 @ 的人收到通知「你被@了：X 在群聊「Y」中@了你」，通知 `extra.message_id` 指向该消息；通知中心点它会打开会话，但不定位到那条消息（C4-24）。
- 已知：@ 候选浮层把「@所有人」渲染成「@@所有人」（W-4）。

### 6.4 回复引用

- 右键 / 悬停「回复」→ 带 `reply_to_message_id` 发送；自动 @ 原发送人。
- 点引用块：右侧打开「回复的消息」面板显示原文（不是在时间线里定位）（C4-20）。
- 跨会话引用、外部群引用正常（W06）。

### 6.5 附件、图片、文件

上传：POST `/productions/upload`（multipart：`file`、`space_id`=会话空间）→ `production_id`、`object_key`、`production_type`（`document` / `image`）。

| 场景 | 行为 |
|---|---|
| 普通群 / 单聊选附件 | 选中即直接发送，无确认（C3-12） |
| AI 单聊选附件 | 先作为 chip 暂存在输入框，跟下一条消息一起发；「开启新话题」不会清掉暂存附件（C4-09） |
| 空文件、.exe、超长中文文件名 | 都可发（W08） |
| 60MB | 前端拦截并提示（W08） |
| 粘贴图片 | 合成 ClipboardEvent 可上传为 `rich_text` + 附件；真实系统剪贴板 Ctrl+V 未验证成功（W21） |
| 拖拽图片 | 触发上传生成 image 消息（W22） |
| 图片预览 | 点击打开查看器：缩放、旋转、适配；右上角下载得到原文件名（C3-13）；首次有「下载文件」引导浮层 |
| 文本文件预览 | 在可编辑编辑器打开，有「保存」「另存为」；非文件所有者点「保存」会在会话空间生成同名新文件，原文件不变（缺陷 a26388a8） |
| 渲染 | 图片经 blob 代理显示（`file_url` 本身是内网 http） |

### 6.6 消息操作条（悬停自己的消息 / 右键）

自己的消息：表情回复、回复、复制、添加到便签、编辑、转发、多选、分享到动态、撤回（T61）。AI 的消息没有编辑和撤回；AI 回复右键只有「复制回合 ID」（C3-20）。外部群里自己的消息没有「编辑」；外部成员的消息只有表情回复 / 回复 / 复制 / 删除该消息。

| 操作 | 接口 / 行为 |
|---|---|
| 编辑 | 编辑态有取消 / 保存；保存后显示「（已编辑）」并持久化（T62）。接口未单独记录 |
| 撤回 | DELETE `/messages/{id}`；有二次确认「确定撤回这条消息？」；两端（及多端）显示「X 撤回了一条消息」，广播 `message.recalled`；无时限 |
| 转发（逐条） | POST `/conversations/{目标会话id}/messages/forward`，`{"mode":"single","message_ids":["572331"]}` → 「已转发到 1 个会话」 |
| 合并转发 | 同上 `mode` 为合并，生成一条「聊天记录」卡片，展开内容完整（W09） |
| 多选 | 出现勾选框，底部「已选 N 条 · 逐条转发 / 合并转发 / 取消」 |
| 复制 | 写系统剪贴板，同时 POST `/clipboard/items`（OS 剪贴板历史） |
| 分享到动态 | POST `/dynamics/from-message`；弹窗说明「默认仅自己可见，仅分享文本」 |
| 添加到便签 | 不发请求，只写浏览器 localStorage `zleap_app-sticky-notes:data`；便签应用默认未安装时看不到；不跨设备（缺陷 5f893cd5） |
| 表情回复 | B12：自动化点击选择器不出现，人工验证正常（未提交） |

### 6.7 已读回执

- 后端记录已读（`clear` 等事件里有 `read_receipt.updated`），但消息对象的 `read_count`、`receipt_flag` 始终为空，界面无已读标识（V-1，已提交）。
- 自己消息旁的小圆圈是已读状态占位（单聊对端已读后出现绿色勾，见 1742 会话）。

### 6.8 内容渲染

| 输入 | 渲染 |
|---|---|
| `**粗体**`、`_斜体_`、`` `代码` `` | strong / em / code（C4-12） |
| `<img src=x onerror=alert(1)>`、`<b>` | 原样显示为文本，无执行（C4-13） |
| URL | 纯文本，不可点击（C4-14，观察项） |
| ``` 代码块 | 不渲染为代码块（C4-15，观察项） |
| emoji | 正常；飞书外部群曾出现 🚀→💉（B25） |
| 外部群 HTML 转义 | 出站被二次转义（B24） |

---

## 7. 群聊与群管理

### 7.1 建群

- UI：消息左上「+」→ 创建群组，页签「用户 / 部门 / AI 同事」。选了 AI 同事，它会自动成为主 Agent，群头部多出「执行记录」（T30）。
- 接口：POST `/conversations`

```json
{
  "name": "群名（≤128 字）",
  "conversation_type": "group",
  "members": [{"member_type":"user","member_id":"1673"},{"member_type":"agent","member_id":"1594"}],
  "member_dept_ids": ["5"]
}
```

- 名称超过 128 字：42200「body.name 不能超过 128 个字符」。
- 缺 `conversation_type`：42200「body.conversation_type 缺少必填字段」。
- 身份约束见第 3 节。建群后系统消息「X 创建了群聊」，群自动带一个会话空间（`space_id`）。

### 7.2 群面板（打开会话面板）

- 头部：群头像、群名、「N 名成员 · M 人在线」。
- 四个页签：成员 / 任务 / 群公告 / 群设置。
- 成员页签：最多显示若干人 +「查看全部」弹窗；底部「添加」「移除」按钮只对有权限的人出现。
- 「查看全部」弹窗：每行显示角色标签（群主 / 管理员 / 我）。
  - 群主看到每个成员行有「···」（设为管理员 / 取消管理员、转让群主）和垃圾桶（移除，确认「确定将 X 移出群聊？」）。
  - 管理员只看到普通成员的垃圾桶，群主行和自己行没有任何操作。
- 任务页签：GET `/tasks?conversation_id=<id>`，空时「当前会话还没有任务」（W-3 已修复）。
- 群公告页签：编辑保存 → PUT `/conversations/{id}` `{"announcement":"..."}`，提示「已更新」。

### 7.3 群设置页签（按角色）

| 区块 | 项 | 群主 | 管理员 | 普通成员 |
|---|---|---|---|---|
| 通知与显示 | 免打扰、置顶聊天 | ✓ | ✓ | ✓ |
| 全员可邀请 | 开关（副标题现为「开启后群成员都可以邀请新成员」） | ✓ | ✓ | ✗ |
| 谁来回答 | 回复模式、主 Agent | ✓ | 未验证 | ✗ |
| 群管理 | 转让群主、清空聊天记录、解散群聊 | ✓ | 清空 + 退出 | 清空 + 退出 |

项目群：群管理只有「清空聊天记录」，不能解散也不能退出（B16 已修复）。外部群：只有免打扰和置顶。

### 7.4 群信息修改

| 用途 | 接口 | 请求体 |
|---|---|---|
| 改名 | PUT `/conversations/{id}` | `{"name":"新群名"}` |
| 公告 | PUT `/conversations/{id}` | `{"announcement":"..."}` |
| 头像 | 1) POST `/resource-files/upload?space_id=<会话空间>&owner_type=conversation&owner_id=<会话id>&resource_type=avatar`（multipart）2) PUT `/conversations/{id}` `{"avatar_key":"..."}` | |
| 邀请模式 | PUT `/conversations/{id}` | `{"invite_mode":"owner_admin"}` 或 `"member"` |
| 回复模式 | PUT `/conversations/{id}` | `{"reply_mode":"auto"｜"all"｜"mentions"}` |
| 主 Agent | PUT `/conversations/{id}` | `{"leader_agent_id":"1594"}` 或 `null` |

UI「编辑信息」弹窗（点抽屉里的群头像打开）：群头像 + 群聊名称；名称 `maxlength=128`，纯空格提示「请输入群聊名称」。改名接口本身不校验空名、超长（129 字返回 50000），但前端已拦截，按规则不算缺陷。

### 7.5 成员管理

| 用途 | 接口 | 请求体 / 说明 |
|---|---|---|
| 成员列表 | GET `/conversations/{id}/members` | 字段 `member_id`、`member_name`、`member_type`（user/agent）、`member_role`（owner/member）、`admin_flag`（0/1）、`muted_flag`、`folded_flag`、`joined_at` |
| 拉人 | POST `/conversations/{id}/members` | **数组**：`[{"member_type":"user","member_id":"1681"}]` → `added:[...]`；传对象会 42200「请求体格式错误（应为成员数组）」 |
| 移除 | DELETE `/conversations/{id}/members/user/{user_id}` | → `removed`，事件 `change_type=left`；系统消息「X 被移出群聊」 |
| 设 / 取消管理员 | POST `/conversations/{id}/members/user/{user_id}/admin` | `{"admin_flag":true}` / `{"admin_flag":false}`；仅群主；无二次确认；事件 `role_changed`；系统消息「X 已被设为管理员」「X 已被取消管理员」；对方界面实时更新 |
| 退群 | POST `/conversations/{id}/leave` | 有 Popconfirm「确定退出该群聊？」；群主调用 40900 |
| 解散 | POST `/conversations/{id}/disband` | body 必须是 `{}`（不传 42200「请求体格式错误」）；确认文案「解散后群聊将不可恢复，群聊空间会移入回收站。确定解散？」；`entity_status: disabled` |
| 转让群主 | UI：查看全部 →「···」→ 转让群主 → 二次确认 | 当前（2026-11-13 回归）确认气泡 `pointer-events:none`，点击穿透、不发请求（dd246890 回归未过）。接口未抓到：`/transfer-owner`、`/owner` 均 404；`/conversations/{id}/transfer` 回「member_type 仅支持 user/agent」（推测 body 为 `{member_type,member_id}`，未验证） |

行为规则：

- 被移出群：该成员会话列表里群立即消失，历史也看不到（设计如此）。
- 重新入群：能看到入群前的全部历史（已确认为预期）。
- 邀请模式 `member`：普通成员邀请后直接入群，没有审批流程（文案已改正，d2750286 测试通过）。
- 群里系统消息：创建群聊、加入群聊、被移出群聊、退出了群聊、被设为 / 取消管理员。

### 7.6 项目群

- 新建项目：POST `/projects` `{"project_name":"..."}`（缺字段 42200「body.project_name 缺少必填字段」）→ 返回 `conversation_id`、`space_id`、`group_id`，自动建群、空间、看板。
- 项目群在通讯录「项目群聊」里，列表带「项目群 · 关联项目」标签，面板有「项目 · 关联项目」区块。
- 把成员加进项目 → 自动进项目群；在项目群里移除成员 / 成员自己退群 → 同时退出项目（是否有意待确认，T84/T85）。
- 项目设置里没有成员管理入口，只能通过项目群增删人。
- 删除项目：DELETE `/projects/{id}?keep_space=false&keep_group=false` → 「项目已删除」，项目群随之消失。

---

## 8. 会话里的 AI

### 8.1 回复模式（群聊）

| reply_mode | UI 文案 | 行为（实测） |
|---|---|---|
| `auto` | 自动（Leader 协调） | 不 @ 时由主 Agent 接话；两个 AI 时只有主 Agent 回复（T55） |
| `all` | 所有 AI 同事回复 | 每个 AI 都回复（T54） |
| `mentions` | 仅被提及的 AI 同事（按钮显示「仅 @」） | 不 @ 不回复（等 25～30 秒无回复）；@AI 或 @所有人 都会触发（767c 已修复）；被 @ 时会把之前没 @ 它的消息也当上下文（T36，待确认） |

- 主 Agent：`leader_agent_id`。清空后会话顶部提示「尚未设置 Leader：当没有 AI 同事适合接话时，这条消息不会有人兜底回复」；群里只有一个 AI 时它仍会接话（T38）。
- 非群主看不到「谁来回答」。
- AI 回复显示「本轮耗时 Ns」。
- 外部群目前不能加 AI 同事（「绑定 Agent」只读，E27 阻塞）。

### 8.2 @AI

- 编辑器插入高亮 chip，请求带 `mention_user_ids:[{type:"agent",id:"1594"}]`。
- AI 回复的 `reply_to_message_id` 指向触发消息。

### 8.3 AI 单聊

- 单聊对象是 AI 同事时，输入框比普通会话多两个按钮：「开启新话题」和「引用 / 技能」。
- 开启新话题：插入 system 消息「用户开启了新话题」，之后的上下文与之前切分（W27）；列表预览变「用户开启了新话题」。
- 生成中再输入：出现「停止并发送 / 编辑排队消息 / 删除排队消息」，提示「继续输入，Enter 排队，本轮结束后发送」（W28）。
- 生成中「取消」：被取消的问题永远没有回复，且下一次回复会把被取消的答案整段拼进来（W-6，高，已提交）。同类「回复串轮」在 d3679fa8、喝水提醒任务里都出现过。
- 没有「重新生成」入口（W30）；AI 回复上没有「执行过程」入口，右键只有「复制回合 ID」（W31 / C3-20）。含 AI 的群头部有「执行记录」。
- 已删除的 AI 同事：会话输入区替换为「该 AI 同事已删除，无法继续发送消息」，面板只剩任务、免打扰、置顶、清空（46d1 已修复）。
- 回合与任务：GET `/conversations/{id}/turns`；GET `/tasks?conversation_id=`；POST `/tasks/{id}/cancel`；有任务执行中做某些操作会 40900「请先取消正在执行的任务」。

### 8.4 AI 常见失败码

| 现象 | 说明 |
|---|---|
| 50300「图片不可读取或当前无权访问。本次模型请求未发送图片」 | 图片无论作为附件还是引用都读不了（与 9364bb49、B4 内网 file_url 同源） |
| 50319 执行失败 | 会议纪要场景（B11 回归未过） |
| 预算耗尽 | 7168958d 已修复 |

### 8.5 「引用 / 技能」入口

- 只在 AI 单聊的输入框出现（按钮 aria-label「引用 / 技能」）；普通群、有 AI 成员的群都没有（R-01）。
- 弹层两个页签：引用、技能。当前会话已装配技能时，「+」按钮显示数量角标。

### 8.6 引用（文件 / 文件夹）

浏览规则：

- 根层「全部空间」：个人空间、AI 同事空间，以及个人空间下的子文件夹（会平铺出现在根层，R-03）。
- 每行两个按钮：「引用」（勾选）、「进入」（下钻）；文件夹内有「上一级」。
- 搜索框只搜当前层，不递归（C4-08）。
- 可多选，底部「已引用 N」+ 已选列表 +「插入」。插入后输入框显示文件 chip，可点「移除引用」。

发送：在 6.2 的 body 里带 `references`：

```json
"references": [
  {"kind":"file","space_id":"12157","object_key":"space/12157/document/20261116/xxx_pw-ref-a.md","name":"pw-ref-a.md"},
  {"kind":"space","space_id":"13391","name":"PW引用子目录"}
]
```

实测结论（2026-11-16，前端 main-Bj1vrb3A.js）：

| 场景 | 结果 |
|---|---|
| 同时引用 md、md、csv、png 4 个文件 | md 与 csv 内容都被正确读取；png 读不出（见 8.4） |
| 引用整个文件夹 | AI 能列出夹内文件并读内容 |
| 只引用不写字 | 回车不发；点发送被后端 40900 拒绝，消息显示「发送失败，点击重试 / 删除」 |
| 插入后移除引用 | 请求不再带 references |
| 引用后、发送前文件被删 | 正常发送；AI 回答文件已删除在回收站，并询问是否恢复 |
| 已发送消息展示 | 气泡底部显示引用 chip（文件 / 文件夹图标区分），附件 + 引用混发两者都显示 |
| 点击气泡里的引用 chip | 无反应（缺陷，已输出给用户手动提交） |
| 切会话 | 输入框里的引用 chip 跟随草稿保留 |

### 8.7 会话技能

| 用途 | 接口 | 说明 |
|---|---|---|
| 可装配技能列表 | GET `/skills-hub/mine` | 当前 10 个，全部「平台内置」：www（脏数据）、文档处理、检索与取证、任务与待办、记忆管理、空间管理、图片生成、界面操作、数据库管理、终端运维 |
| 当前会话已装配 | GET `/conversations/{id}/skills` | `[{id,skill_key,skill_name}]` |
| 装配 | POST `/conversations/{id}/skills` | `{"skill_id":"49"}`，返回装配后的完整列表 |
| 移除 | DELETE `/conversations/{id}/skills/{skill_id}` | 返回剩余列表 |

规则：

- 弹层说明「装配后在当前会话持续生效，可随时手动移除；不会修改 AI 同事的长期配置」；实测 `GET /agents/{id}` 不变。
- 可同时装配多个；底部「已装配」区显示可 × 的 chip。
- 开启新话题、刷新页面后仍然生效。
- 搜索框按名称、skill_key、描述匹配；无结果「没有匹配的技能」。
- 装配不是能力开关：移除所有技能后，超级助手仍能建待办（S-08，待产品确认预期）。

已知 skill_key：research（检索与取证，id 49）、task_tracking（任务与待办，50）、memory_curation（记忆管理，51）。

---

## 9. AI 同事、技能中心、SOUL 广场、配置模板

### 9.1 创建 AI 同事

- 入口：AI 同事 app →「创建 AI 同事」（左侧菜单连点也能正常弹出，4039 已修复）。
- 弹窗字段：形象（随机样式 / 挑一个形象）、名字、工作定位。工作定位格式：「冒号前用动词开头写一句话职责，冒号后写怎么干、按什么验收」；新同事的开场白只用冒号前那句。
- 高级设置：SOUL.md、运行时偏好、按执行位默认模型、专属 LLM 配置。
- 接口：POST `/agents` → 「创建成功」。
- 详情页按钮：发消息、打开空间、分享配置、编辑资料、停用 AI 同事。
- 删除：DELETE `/agents/{id}` →「Agent 已删除」；但 GET `/agents/{id}` 仍返回完整数据（B7 未修复，读接口要自己判断状态）。
- 头像 `file_url` 是内网 http（B4 未修复）。

### 9.2 技能中心

| 用途 | 接口 |
|---|---|
| 我的技能 | GET `/skills-hub/mine` |
| 市场 | GET `/skills-hub?keyword=&sort=...` |
| 安装 / 卸载 | POST / DELETE `/skills-hub/skills/{id}/install` |
| 装配到 AI 同事 | POST `/agents/{agent_id}/assembly/batch` →「装配成功」；查看 GET `/agents/{id}/assembly` |
| 新建技能 | POST `/skills-hub/skills` →「技能已创建，可在详情里发布到共享市场」 |
| 删除技能 | DELETE `/skills-hub/skills/{id}`，有二次确认「删除技能「X」…」（B5 已修复） |

新建技能向导（3 步）：第 3 步「测试」必须通过，「下一步」才可用；没有「仍然保存」出口。如果 AI 自动编排出强制调用工具的步骤（例如删除文件），测试可能反复失败，只能放弃。简单技能（如固定回复「PW打招呼」，无工具）能顺利走通。

### 9.3 SOUL 广场、模板、能力

- SOUL 广场：10+ 人设，支持「问答选 SOUL」「抽取人设」；详情含示例回复和完整 SOUL.md（LaTeX 问题 B13 已修复）。
- 应用人设：POST `/agents/{id}/soul-preset`，有二次确认（说明技能/权限/消息不变）→「已更新 AI 同事人设」。
- 分享配置：POST `/agent-templates` `{"agent_id":"1854","title":"…","description":"…"}` → 模板 id；说明不分享空间、文件、会话、凭据；跨企业可见且能读到 system_prompt（待讨论）。
- 能力诊断：显示注入工具数（42）和描述长度（36005/56000）；「工具与 MCP」页显示「暂未登记 MCP 服务器」，没有登记入口。
- 连接器页：飞书、企业微信、钉钉、微信、QQ、个人邮箱、语雀、Notion、腾讯文档、腾讯微云等。

---

## 10. 外部群聊（飞书 / 钉钉 / 企业微信）

### 10.1 整体链路

1. 文件夹 app → 数据源接入 → 数据源广场（20 个渠道）→「飞书 CLI 消息」/「钉钉 CLI 消息」/「企业微信 CLI 消息」→ 连接这个渠道。
2. 扫码（或设备码链接）授权 → 选要采集的群 → 更多设置（名称、输出空间、Cron、自动同步知识库）→ 完成连接，生成「数据源配置」。
3. 消息 app → 创建 → 外部群聊设置 → 绑定外部群聊：选数据源配置 → 选外部群 → 可填自定义群名 → 绑定。
4. 绑定后生成一个外部群会话（列表带「飞书 / 钉钉 / 企业微信」标签）和一个独立归档空间，双向收发。

### 10.2 接口

| 用途 | 接口 | 请求 / 说明 |
|---|---|---|
| 发起 CLI 授权 | POST `/connector-cli-auth/{tool_key}/start` | tool_key：`feishu_cli_chat`、`dingtalk_cli_chat`；返回二维码、设备码（如 4J86-TLSZ）、在浏览器中打开的链接、`auth_flow_id` |
| 轮询授权状态 | GET `/connector-cli-auth/{tool_key}/status?auth_flow_id=...` | 钉钉后端约 40 秒轮询一次 |
| 授权后可选群 | GET `/connector-cli-auth/{tool_key}/conversations` | 钉钉支持服务端 query 搜索；飞书搜索不生效（B19） |
| 企微扫码 | POST `/connector-qr/wecom_cli_chat/start` → GET `/connector-qr/wecom_cli_chat/status?session_id=...` | |
| 企微验证连接 | POST `/external-im/wecom-cli-chat/verify` | 「验证成功 / 已连接」 |
| 企微获取群聊 | GET `/external-im/wecom-cli-chat/discovered?config_id=...` | 实测始终 `{"list":[]}`（未定位原因，企微测试已暂停） |
| 创建数据源配置 | POST `/connector-configs` | `{"config_name":"…","config_json":{"initial_window_hours":24,"chat_list":[{"chat_id":"oc_…","chat_name":"…"}],…},…}`；不选群前端拦截「请至少选择一个采集资源」 |
| 我的数据源 | GET `/connector-configs?tool_key=...`、GET `/connector-configs/{id}` | |
| 停用 / 启用 | POST `/connector-configs/{id}/disable` | `{"disabled":true}` / `false`；缺字段 42200「body.disabled 缺少必填字段」 |
| 删除数据源 | DELETE `/connector-configs/{id}` | 会连带删除已绑定的外部群会话（B29） |
| 已绑定外部群 | GET `/external-im/chats` | |
| 绑定外部群 | POST `/external-im/chats` | `{"config_id":"92","tool_key":"feishu_cli_chat","external_chat_id":"oc_d4fe1d2a…","chat_name":"自定义名"}` |
| 解绑 | DELETE `/external-im/chats/{conversation_id}` | |
| 改绑定 AI | PUT `/external-im/chats/{id}` `{agent_ids}` | 404，不支持（E27） |

### 10.3 收发行为（实测）

| 方向 | 飞书 | 钉钉 |
|---|---|---|
| 授权 | 需扫码 2 次（应用 + 账号登录），事先没说明（B18） | 授权后约 40 秒才变「已授权」 |
| 自定义群名留空 | 显示 `feishu_cli_chat 会话 oc_xxx`（B20） | 自动预填钉钉群名 |
| 重复绑定同一群 | 不拦截，静默改原会话名（B21） | 同 B21 |
| 绑定副作用 | — | 每次绑定 / 重绑往真实群发一条 `OS-ID-xxx`（T1） |
| 入站文本 / 多人 | 正常；授权人本人显示成 open_id（B22） | 正常 |
| 入站图片 / 文件 | 正常 | 图片多出「[IMAGE下载失败]」或原始 JSON（T7） |
| 入站 @ / 编辑 | 显示原始 `<p>…</p>`（B23） | @ 显示「@乐晓轩(乐晓轩)」 |
| 入站表情 | 正常 | 显示 `[忍者]` 短码（T6） |
| 入站撤回 | 未同步、无提示 | — |
| 出站发送身份 | 授权人本人（非机器人） | 授权人本人 |
| 出站特殊字符 | 二次 HTML 转义（B24），🚀→💉（B25） | `<b>` 标签被吞 + OS 回显成两条（T4） |
| 出站长文本 | 约 450 字正常 | 470 字永久卡在 retrying（T3） |
| 出站 @外部成员 | 真正的 @，`{type:"external",id:"open_id:…"}` | — |
| 出站撤回 | 外部显示「你撤回了一条消息」 | 接口成功但钉钉未撤回（T5） |
| 出站可用性 | 绑定后即可用 | 部分会话永久「钉钉账号自动验证中」（T2）；40900「钉钉账号自动验证中，请稍后再发送」 |
| 发送失败展示 | 停用后「同步失败」，悬停「外部会话、来源或连接器已停用」 | 只有红叹号，无原因、无重试 |

外部群会话能力受限：输入框只有表情和语音（无附件、无会议）；自己的消息不能编辑；群设置只有免打扰、置顶，不能拉人、不能加 AI。AI 不能读取已同步的外部群消息（B26）。

### 10.4 生命周期

| 操作 | 确认文案 | 实际 |
|---|---|---|
| 解绑 | 「会话将停止同步，但历史消息和空间文件会保留」 | 会话从列表消失，读历史 40400「会话不存在或已解散」；归档空间在。重新绑定会复用原会话，历史回来（软删除）（B27） |
| 停用数据源 | 无二次确认 | 发送标「同步失败」；会话顶部无提示（B28）；重新启用后新消息正常，失败的无重试 |
| 删除数据源 | 「关联任务将停用，历史实例与产出保留」 | 已绑定的外部群会话一起被删（B29，高） |

### 10.5 安全与隔离

- 同企业其他成员看不到他人的数据源、外部群；向他人外部群发消息 40300「您不是该会话成员」。
- 跨企业、游客对配置的读 / 绑 / 解绑 / 停用 / 删除全部 40300。
- 企微：GET `/connector-configs/94` 会明文返回 RSA 私钥、机器人 secret、会话存档 secret，`configured_sensitive_fields` 为空（高危，企微暂停时尚未提交）。飞书配置的敏感字段（access_token、client_secret 等）有正确列入 `configured_sensitive_fields`。

---

## 11. 消息 App 内的其他模块

### 11.1 任务（侧栏「任务」，底层是多维表格）

- 建清单、建任务、指派、优先级、完成、评论都正常（W01）。
- 被指派人收到通知「你被指派了任务」，点通知跳到任务模块（22e2 已修复）。
- 任务助手会话（`conversation_source=bitable_tasks`）推送「任务已完成」等卡片。
- 接口：GET `/tasks`、`/tasks?conversation_id=`；底层 `/bitable/...`。

### 11.2 多维表格

| 用途 | 接口 |
|---|---|
| 新建表 | POST `/bitable/bases`、POST `/bitable/bases/from-template` |
| 查询记录 | POST `/bitable/tables/{id}/records/query` |
| 新增记录 | POST `/bitable/tables/{id}/records` |
| 改单元格 | PATCH `/bitable/records/{id}/cells` |
| 评论 | POST `/bitable/records/{id}/comments` |

### 11.3 待办

- GET `/todos`、`/todos?keyword=`；DELETE `/todos/{id}` →「待办已删除」。
- AI（超级助手）可直接建个人待办，返回 ID（S-06）。

### 11.4 动态

- POST `/dynamics`（发布，可选 friend 可见）、POST `/dynamics/{id}/like`、POST `/dynamics/{id}/comments`、DELETE `/dynamics/{id}`、POST `/dynamics/from-message`（消息分享到动态，默认仅自己可见、只分享文本）。跨企业看不到对方动态（W03）。

### 11.5 通知

- GET `/notifications?limit=N` → `data.list[]`：`notification_id`、`category`（message 等）、`title`（「你被@了」「新消息」「任务已完成」「你被指派了任务」「任务有新评论」）、`content`、`target_type`/`target_id`、`extra`（`aggregate_key` 如 `conv:1982:mention`、`message_id`、`count`）、`read_flag`。
- 同类通知会聚合（「（+2）」）。
- 已读过的会话，相应 @ 通知仍是未读（C4-24）。
- 免打扰会话不产生通知。
- 浏览器 `Notification.permission` 为 denied 时无引导；Dock 没有未读角标（W34）。

### 11.6 会议

- 输入框「发起会议」→ 会议应用打开（会议号），无摄像头 / 麦克风时以旁听模式入会，群里出现会议邀请卡片（T56）。
- 会议结束发「会议纪要素材」，由 AI 生成纪要；当前只剩一个 AI 响应但执行失败 50319（B11 回归未过）。

### 11.7 设置

- 通用、用量、快捷键。用量接口 GET `/llm-configs/usage/stats?range=24h|7d` 返回 50000（W-1）。
- 快捷键：Ctrl+B 收起 / 展开会话列表；Ctrl+Shift+B 收起 / 展开侧边栏（焦点在输入框时 Ctrl+B 不生效）。
- 外观：顶栏切深色，`data-theme=dark`，全局适配（T82）。

### 11.8 简易模式

- 左下「简易模式」：消息 app 铺满，右侧「工作台」（桌面投影 + 应用页签 +「打开应用」），按钮变「退出简易模式」。
- 「打开应用」菜单鼠标点不中（B8，已修复）；键盘搜索 + 回车可加页签。

### 11.9 桌面与便签

- GET `/desktop`：返回布局、壁纸、`space_id`。管理员新建的用户返回 40400「桌面空间不存在（§5.4.1「不允许缺失」：请在事务内调用 ensure_for_user）」，小组件商店提示「桌面未能同步」（080d6f8d）。
- 便签应用 `sticky-notes` 是内置应用，默认未安装：GET `/apps?keyword=便签` 看 `installed`；应用中心安装 →「安装到你的个人应用。安装不授予 Agent 调用权限…」确认 → 打开后能看到「添加到便签」写入的内容。

### 11.10 应用相关（消息里的入口）

- 资料卡「分享应用给他」：只发卡片，不代为安装；跨企业需互为好友；对方点「在商城中查看」跳应用详情（T70）。
- 资料卡「他安装的应用」：GET `/apps/installed?user_id=...`（T69）。
- 安装：POST `/apps/{id}/install`；卸载 DELETE `/apps/{id}/install`；应用列表 GET `/apps`、`/apps/installed`、`/app-center/catalog`。

---

## 12. 文件夹 app（空间与文件）

> 说明：12.1–12.8 为前期顺带覆盖的结论；2026-11-17 已做文件夹 app 完整测试，见 12.9 与《文件夹app测试报告-20261117.md》。

### 12.1 窗口结构

- Dock「文件夹」→ 窗口 `.ds-window[data-app-id="space"]`。
- 顶部：前进 / 后退、面包屑（如「我的文件」）、网格 / 列表视图切换、「搜索空间内容」。
- 底部状态栏：左「空间内项目：N/N」，右「共 N 个可见空间」。
- 左侧导航：

| 分组 | 入口 | 内容（实测） |
|---|---|---|
| — | 最近使用 | 最近打开的文件 |
| 个人 | 我的文件（右侧有「+」新建） | 个人根空间（purpose=root）。里面有：我的音乐、Desktop、各 AI 同事空间（如「PW测试助手B的空间」）、手动建的文件夹、外部群聊归档（以 .md 文件形式出现，如「6.22 群 飞书CLI」「测试钉钉内部群聊1」）、带锁图标的权限受限文件夹 |
| 其他 | 项目文件 | 参与的项目空间（space_kind=team，purpose=project，visibility=members） |
| 其他 | 与我共享 | 别人共享给我的空间，如「Zleap部门空间 · 组织空间」「Zleap部门群 · 群聊共享空间」「他人超级助手的空间」，底部显示「我的权限」 |
| 其他 | 本地文件 | 本地文件入口（未测） |
| 其他 | 数据源接入 | 「我的数据源」「数据源广场」两个页签（见 12.5） |
| 其他 | 回收站 | 删除的文件 / 文件夹（未测还原） |

- 列表视图有「筛选区域」：当前入口、类型、标签（所有标签）、重置；列：应用名称、大小、格式、修改时间、状态。

### 12.2 空间模型（接口字段）

空间对象（`GET /spaces`、`POST /spaces` 返回）关键字段：

| 字段 | 取值（实测） |
|---|---|
| `space_kind` | `personal`（个人）、`team`（项目 / 团队） |
| `purpose` | `root`（个人根空间）、`folder`（文件夹）、`project`（项目空间）；另有会话空间、AI 同事空间、组织空间、群聊共享空间（字段值未单独记录） |
| `visibility` | `private`、`members` |
| `anchor_type` | `account`（个人根）、`parent`（子文件夹）、`project` |
| `carrier` | `object`（文件夹）、`node`（项目空间） |
| `owner_id`、`parent_id` | |

各类空间的产生方式：

| 空间 | 什么时候产生 |
|---|---|
| 个人空间「X的空间」 | 账号创建时（如成员B 12157） |
| AI 同事空间「X的超级助手的空间」 | 创建 AI 同事时；里面有 SOUL.md、日记等 |
| 会话空间 | 建群 / 单聊时自动建，聊天附件存这里；解散群聊时移入回收站 |
| 项目空间「项目名的空间」 | 新建项目时自动建 |
| 外部群归档空间 | 绑定外部群聊时独立生成，解绑 / 删数据源后保留 |
| Desktop | 桌面布局与壁纸（`.desktop-layout.json`）；管理员新建的用户没有（见 080d6f8d） |

### 12.3 新建文件夹与文档

- 内容区右键菜单：「新建文件夹 / 新建文档 › / 导入文件 / 数据源接入」（项目空间里最后一项是「重新载入」）。
- 「新建文档」子菜单：Word（.docx）、电子表格（.xlsx）、演示文稿（.pptx）、文本文档（.txt）、Markdown（.md）、合议文档（.hydoc）。桌面右键也有同样的「新建文档」。
- 新建文件夹弹窗：「文件夹名称 / 取消 / 创建」→ POST `/spaces` `{"name":"…","parent_id":"<当前所在空间id>"}`。
- 落点规则（7e50 回归，2026-11-13，已确认）：
  - 在项目空间内容区右键新建 → `parent_id` = 项目空间（如 13374），正确落在项目空间。
  - 左侧「个人 · 我的文件」旁的「+」/「新建」是个人空间入口，`parent_id` = 个人根空间，落在「我的文件」，与项目无关。
  - 项目空间已无单独的「新建文件夹」按钮入口，只能右键。
- 删除文件夹：DELETE `/spaces/{id}` →「删除成功」，进回收站。

### 12.4 文件

| 用途 | 接口 | 说明 |
|---|---|---|
| 文件列表 | GET `/productions?space_id=…&page_size=100` | `production_id`、`production_type`（document / image）、`object_key`（`space/<空间>/<类型>/<日期>/<hash>_<文件名>`）、`file_url`（内网 http）、`thumbnail_key`、`content_revision`、`producer_type/producer_id/producer_name` |
| 上传 | POST `/productions/upload`（multipart `file` + `space_id`） | 「文件上传成功」；空文件 40000「文件为空，无法上传」；同名文件不覆盖，生成新 production |
| 删除 | DELETE `/productions/{id}` | 「产出已删除」，事件 `production.deleted`，进回收站 |
| 下载外部群媒体 | GET `/spaces/{id}/objects/space/{id}/connector/feishu_media/.../download` | 外部群入站图片 / 文件 |
| 读文件 | POST `/files/read` `{production_id}` | 无权限 40300「无权读取该文件」 |
| 文件元数据 | GET `/spaces/{space_id}/objects/{object_key}/metadata` | 无权限 40300 |
| 空间内容 | GET `/spaces/{id}/contents` | `content_type=production`、`title`、`preview` |
| 子空间 | GET `/spaces?parent_id=…&limit=50`、GET `/spaces/{id}/children?limit=100` | |
| 引用关系 | GET `/spaces/{id}/refs` | 打开项目空间时前端会调用 |
| 资源文件（头像） | POST `/resource-files/upload?space_id=&owner_type=&owner_id=&resource_type=avatar`、POST `/resource-files/avatars/agent/{id}`、GET `/resource-files/subjects?owner_type=agent&ids=…` | 群头像、AI 同事头像 |

- 打开文件：图片在查看器打开（缩放 / 旋转 / 下载）；文本类在可编辑编辑器（`cloud-doc` 窗口）打开，有「保存 / 另存为」。非所有者「保存」会生成同名新文件（a26388a8）。
- 同名文件：多次上传同名文件会并列出现两份（引用面板里能看到两个 pw-ref-a.md）。

### 12.5 数据源接入（外部群聊前置）

- 「我的数据源」：已建的数据源配置卡片，状态（运行中等），可停用 / 删除；空状态文案「还没有数据源配置，点击上方「新建数据源」创建」，但上方没有该按钮，入口实际在「数据源广场」（B17）。
- 「数据源广场」：20 个渠道（飞书机器人、飞书 CLI 消息、飞书云文档 CLI、钉钉 CLI 消息、钉钉云文档 CLI、企业微信 CLI 消息等），全部 / 按渠道筛选；卡片显示「已连接 N 个」。
- 连接流程、接口、各平台差异见第 10 节。
- 「更多设置」的「输出空间」决定采集结果写到哪个空间；「自动同步知识库」开关默认关；Cron 只能选 5 个预设。

### 12.6 权限与隔离

- 个人空间、文件夹默认 `private`，只有自己可见；项目空间对项目成员可见（`members`）。
- 他人未授权的文件：读内容、读元数据都是 40300。
- 「与我共享」显示组织空间、群聊共享空间、他人 AI 同事空间及「我的权限」。
- 带锁图标的文件夹是权限受限的文件夹（如「QA回归-1112-权…」），具体权限配置流程未测。
- 访问权限设计（2026-11-09 讨论，非实测）：建议技能 / 模板按「仅自己 / 指定同事或好友 / 本企业 / 公开」分层并加发布审核；目前技能 `visibility` 默认写死 `enterprise`。

### 12.7 AI 与文件夹

- 超级助手可以列出空间文件（「你当前这个会话的空间是空的…个人空间里也一样没有文件」）。
- 超级助手可以创建文件夹（072ecfef，在其他分组，未回归）和删除文件夹：删除是移入回收站，助手会说明「这是可恢复的删除」（4af9 测试通过）。
- 在 AI 单聊用「引用」选文件 / 文件夹后，AI 能读取内容；文件被删后 AI 能识别它在回收站并提议恢复（见 8.6）。
- AI 回复里的文件卡片可点击打开；生成长文时 AI 可能把正文写成文件存到空间。

### 12.8 与其他模块的联动

| 场景 | 结果 |
|---|---|
| 解散群聊 | 群聊空间移入回收站（确认文案里有说明） |
| 删除项目 | 弹窗有「保留项目空间（归档）」「保留项目分组」两个勾选；都取消时 `DELETE /projects/{id}?keep_space=false&keep_group=false`；项目设置危险区提示「空间内产出如需保留请先导出，删除后不可恢复」 |
| 解散项目群（B16 修复前） | 项目和项目空间都还在 |
| 外部群解绑 / 删数据源 | 会话没了，归档空间保留 |
| 聊天发附件 | 文件写入会话空间 |
| 会话内「文件」页签 | 列出会话空间文件 |

### 12.9 完整测试（2026-11-17）

文件夹 app 已单独完整测试，**完整功能逻辑、右键菜单、30+ 个接口、权限模型（r/w/x、允许/拒绝、拒绝优先）、回收站、转移所有权、标签、搜索、知识库同步、大文件分片上传等，以 `文件夹app测试报告-20261117.md` 为准**。要点：

- 新建/重命名文件夹：POST `/spaces`、PUT `/spaces/{id}`；同名 40900「空间名称已存在」；UI 限 20 字。
- 上传：先 POST `/productions/name-conflicts` 查重 → 冲突弹窗（覆盖 / 保留两者）→ POST `/productions/upload`；大文件走 `/productions/multipart/init` + 分片。
- 重命名文件：PATCH `/productions/{id}` `{file_name}`；复制粘贴 / 另存：POST `/productions/copy`；剪切粘贴 / 移动 / 拖拽：POST `/productions/move` `{production_ids,space_ids,target_space_id}`。
- 删除：DELETE `/productions/{id}`、DELETE `/spaces/{id}`、批量 POST `/spaces/batch-delete`；回收站 GET `/trash`、恢复 POST `/{productions|spaces}/{id}/restore`、彻底删除 DELETE `.../purge`。
- 共享：PUT `/spaces/{id}/whitelist` 或 `/resources/production/{id}/whitelist` `{subject_type,subject_id,perm_mask}`；拒绝 `.../blacklist`；撤销 DELETE `.../whitelist/user/{uid}`。
- 转移所有权：POST `/spaces/{id}/transfer` `{new_owner_id}`（不可逆、无确认）。
- 标签：POST/DELETE `/tag-bindings/production/{id}`；搜索：GET `/search/stream?scope=my_space|all_spaces&keyword=`。
- 知识库：POST `/productions/{id}/sync-knowledge`；任务状态 GET `/tasks/{id}/instances`。

### 12.10 接口速查

| 用途 | 接口 | 说明 |
|---|---|---|
| 我的空间列表 | GET `/spaces` | 个人空间（purpose=root）、AI 同事空间、会话空间等 |
| 子空间 | GET `/spaces?parent_id=…`、GET `/spaces/{id}/children` | |
| 内容 | GET `/spaces/{id}/contents` | `content_type=production`… |
| 引用关系 | GET `/spaces/{id}/refs` | |
| 新建文件夹 | POST `/spaces` | `{"name":"…","parent_id":"12157"}` → `purpose:folder` |
| 删除文件夹 | DELETE `/spaces/{id}` | 「删除成功」 |
| 文件列表 | GET `/productions?space_id=…&page_size=100` | `production_id`、`production_type`（document/image）、`object_key`、`file_url`（内网 http）、`thumbnail_key`、`producer_*` |
| 上传 | POST `/productions/upload`（multipart `file` + `space_id`） | 「文件上传成功」；空文件 40000「文件为空，无法上传」 |
| 删除文件 | DELETE `/productions/{id}` | 「产出已删除」，进回收站（AI 能感知并提示恢复） |
| 读无权限文件 | POST `/files/read`、GET `/spaces/{space_id}/objects/{object_key}/metadata` | 40300「无权读取该文件」 |

---

## 13. 错误码字典（实测）

| code | message | 触发场景 |
|---|---|---|
| 0 | success / 各类成功文案 | |
| 40000 | 文件为空，无法上传 | 上传 0 字节文件到空间 |
| 40100 | 缺少认证凭据 | 未带 / 失效 token |
| 40300 | 您不是该会话成员 | 非成员读写会话（含超管） |
| 40300 | 仅群主或管理员可邀请成员 | owner_admin 模式下普通成员拉人 |
| 40300 | 仅群主或管理员可执行该操作 | 普通成员改群信息 / 移除成员 |
| 40300 | 仅群主可执行该操作 | 管理员设管理员 / 解散群 |
| 40300 | 不能移除群主 | |
| 40300 | 仅发送者本人可撤回消息 | |
| 40300 | 您未绑定部门，且与对方不是好友，无法发起单聊 / 无法拉入群聊 | |
| 40300 | 对方「X」与您不在同一企业，且你们不是好友，无法拉入群聊 | |
| 40300 | 只能管理自己的连接器配置 / 只能解绑自己拥有的外部群聊 | |
| 40300 | 无权读取该文件 | |
| 40400 | 会话不存在或已解散 | 解绑 / 解散后读取 |
| 40400 | 桌面空间不存在（§5.4.1…） | 新建用户 GET /desktop |
| 40900 | 仅单聊支持删除（群聊请解散或退群） | DELETE 群会话 |
| 40900 | 群主不能退群，请转让群主或解散群聊 | |
| 40900 | text 消息必须携带内容 | 只带引用不带文字 |
| 40900 | 请先取消正在执行的任务 | 有执行中任务时操作 |
| 40900 | 钉钉账号自动验证中，请稍后再发送 | 钉钉出站 |
| 42200 | 参数校验失败: body.conversation_type 缺少必填字段 | 建会话缺字段 / 用错字段名 |
| 42200 | 参数校验失败: body.name 不能超过 128 个字符 | 建群 |
| 42200 | 参数校验失败: body.mention_user_ids.0 必须是对象 | |
| 42200 | 参数校验失败: body.project_name 缺少必填字段 | |
| 42200 | 参数校验失败: body.disabled 缺少必填字段 | 停用数据源 |
| 42200 | 参数校验失败: body.entity_status 包含未允许的字段 | PUT 带了不允许的字段 |
| 42200 | 请求体格式错误（应为成员数组） | 拉人 body 不是数组 / 解散不带 body |
| 42200 | keyword 必填 | 会话搜索用错参数 |
| 50000 | 服务内部错误 | 用量统计；改群名超 128 字 |
| 50300 | 图片不可读取或当前无权访问 | AI 读图 |
| 50319 | 执行失败 | 会议纪要 |
| 404 | `{"detail":"Not Found"}` | 接口不存在（如 `/transfer-owner`、`/conversations/{id}/admins`） |

---

## 14. 已知缺陷与当前状态（截至 2026-11-17）

飞书任务清单 zleap-os-v1.0.1，默认分组。「状态」为最后一次回归结论。

### 14.1 消息 App / AI

| 编号 | 飞书 guid | 问题 | 优先级 | 状态 |
|---|---|---|---|---|
| B1 | — | 退群 / 解散按钮无响应 | 高 | 已修复 |
| B3 | d9706dd4 | 建群整选部门后端拒绝 | 中 | 测试通过 |
| B4 | 56bd12cf | 头像 / 文件 file_url 是内网 http | 中 | 回归未过 |
| B5 | f7f0b6cd | 删除在用技能无确认 | 低 | 测试通过 |
| B6 | f1ed0ce1 | 侧栏文案截断 | 低 | 测试通过 |
| B7 | 7933fa9a | 删除助手后 GET 仍 200 | 低 | 回归未过 |
| B10 | 3487a289 | 无数据源时缺引导 | 低 | 测试通过 |
| B11 | 0a2c2ed3 | 会议纪要多 AI / 失败 | 中 | 回归未过（部分修复） |
| B13 | b7bdb541 | SOUL LaTeX | 低 | 测试通过 |
| B14 | 2fbfc211 | 窄屏不自适应 | 中 | 已提交 |
| B16 | a95115eb | 项目群可单独解散 | 中 | 测试通过 |
| W-1 | 6e018abd | 用量统计 50000 | 中 | 已提交 |
| W-2 | dd246890 | 转让群主（确认气泡点击穿透） | 中 | 回归未过 |
| W-3 | 86022b56 | 群任务页签恒为 0 | 低 | 测试通过 |
| W-4 | aab59d03 | @@所有人 | 低 | 已提交 |
| W-5 | 668ee02c | 断网无失败态 | 中 | 已提交 |
| W-6 | 934be3ba | 取消生成后答案拼进下一回 | 高 | 已提交 |
| V-1 | e2cb83c5 | 已读回执不回填 | 中 | 已提交 |
| V-2 | bc6f62a1 | 好友申请弹窗不关 | 低 | 已提交 |
| — | 080d6f8d | 新建用户无桌面空间 | 中 | 已提交（开发中） |
| — | 5f893cd5 | 便签只写本地 / 未安装无处看 | 低 | 已提交 |
| — | d2750286 | 全员可邀请文案写审批 | 低 | 测试通过 |
| — | 67e4ea97 | 无「有人@我」标记 | 低 | 已提交 |
| — | a26388a8 | 非发送者保存生成同名副本 | 低 | 已提交 |
| — | 用户手动提交 | 引用文件在已发送消息不展示 | 低 | 新版已修复，可改测试通过 |
| — | 待用户手动提交 | 已发送消息里的引用 chip 点不开 | 低 | 待提交（开发中） |
| 4039 / 46d1 / 767c / d367 / 7168 / fdde / 22e2 / 1a7b / c165 / 7e50 | — | 第二轮回归 10 条 | — | 测试通过 |
| 9364bb49 | — | AI 读图 50300 | 中 | 用户已置测试通过；2026-11-16 复测仍 50300 |
| 03da / 58fc | — | 分享无权限应用 toast / 下级部门应用同步 | 高 | 用户自验 |

### 14.2 外部群聊

飞书 B17–B29（B17/B18/B19→乐晓轩，B20–B25/B28/B29→陈予浠，B26→邓祥柏，B27→黄永丰），钉钉 T1–T7（黄永丰，开发中），guid 见 `.lark/submitted.md`。企微问题（获取群聊为空、配置接口明文泄露密钥）尚未提交。

### 14.3 观察项（未提交）

URL 不可点、``` 不渲染代码块；会话列表无右键菜单 / 无法在界面删除单聊；通知点击不定位消息、已读会话通知仍未读；AI 单聊附件暂存与普通会话直接发送不一致；「开启新话题」不清暂存附件；「引用 / 技能」只在 AI 单聊；引用面板子文件夹平铺到根层；引用搜索不递归；会话技能不门控能力；平台内置技能里有脏数据「www / 嗡嗡嗡」（protected、不可删）；仅 @ 模式下未 @ 的消息仍进上下文；踢出项目群 = 移出项目；AI 回复串轮；无重新生成、无执行过程入口。

---

## 15. 推荐调用流程（Agent Playbook）

以下均假设已拿到 `AUTH`，用第 2.2 节的 `api()`。每步先看 `code`，非 0 按第 13 节处理。

### P1 给某人发一条消息

1. 单聊：`POST /conversations {"conversation_type":"single","member_type":"user","member_id":"<uid>"}` → 拿 `id`（已存在会返回原会话）。若 40300「未绑定部门 / 非好友」→ 先走 P6 加好友，或换已绑定部门的账号。
2. `POST /conversations/{id}/messages {"content":"…","message_type":"text","client_msg_id":"c_<uuid>"}`。
3. 验证：`GET /conversations/{id}/messages?limit=5&direction=older` 看到该消息。

### P2 在群里 @ 某人 / 某 AI

1. `GET /conversations/{id}/members` 取对方 `member_id`、`member_type`、`member_name`。
2. 发消息时 `content` 以「@名字 」开头，`mention_user_ids:[{"id":"…","name":"…","type":"user"|"agent"}]`；@所有人用 `{"name":"所有人","type":"all"}`。
3. 群 `reply_mode=mentions` 时只有被 @ 的 AI 会回复。

### P3 建群并配置 AI

1. `POST /conversations {"name":"…","conversation_type":"group","members":[{"member_type":"user","member_id":"…"},{"member_type":"agent","member_id":"<agent>"}]}`（可加 `member_dept_ids`）。
2. 选了 AI 时主 Agent 自动设置；如需改：`PUT /conversations/{id} {"leader_agent_id":"…"}`。
3. 回复模式：`PUT /conversations/{id} {"reply_mode":"auto"|"all"|"mentions"}`。
4. 邀请权限：`PUT /conversations/{id} {"invite_mode":"owner_admin"|"member"}`。
5. 公告：`PUT /conversations/{id} {"announcement":"…"}`。

### P4 成员与角色

- 拉人：`POST /conversations/{id}/members [{"member_type":"user","member_id":"…"}]`（必须是数组）。
- 移除：`DELETE /conversations/{id}/members/user/{uid}`。
- 设管理员（仅群主）：`POST /conversations/{id}/members/user/{uid}/admin {"admin_flag":true}`；取消传 false。
- 退群：`POST /conversations/{id}/leave`（群主会 40900，需先转让或解散）。
- 解散（仅群主）：`POST /conversations/{id}/disband {}`。
- 转让群主：当前 UI 有入口但确认点不了（W-2），接口未确认，暂不要依赖。

### P5 让 AI 基于空间文件回答

1. 文件不在空间时先上传：`POST /productions/upload`（multipart `file` + `space_id`=个人空间）→ 拿 `object_key`。
2. 在与 AI 的单聊发：`{"content":"问题","message_type":"text","client_msg_id":"…","references":[{"kind":"file","space_id":"…","object_key":"…","name":"…"}]}`；整个文件夹用 `{"kind":"space","space_id":"…","name":"…"}`。
3. 必须带文字，否则 40900。图片当前读不了（50300）。
4. 回复在 `GET /conversations/{id}/messages` 最新的 `sender_type=agent` 消息里；AI 可能要 15～60 秒。

### P6 加好友（跨企业 / 游客）

1. `GET /contacts/discover?keyword=<手机号>` → 看 `is_friend`。
2. `POST /friend-requests`（目标用户）→ 对方在「新的朋友」接受。
3. 成为好友后才能单聊、拉同群。

### P7 给会话装配技能

1. `GET /skills-hub/mine` 选技能 id（避开 id 21「www」）。
2. `POST /conversations/{id}/skills {"skill_id":"<id>"}`；`GET /conversations/{id}/skills` 确认。
3. 用完 `DELETE /conversations/{id}/skills/{skill_id}`。装配只影响当前会话。

### P8 撤回 / 转发 / 搜索

- 撤回（仅自己的消息）：`DELETE /messages/{id}`。
- 转发：`POST /conversations/{目标}/messages/forward {"mode":"single","message_ids":["…"]}`。
- 搜索：`GET /conversations/{id}/messages/search?limit=20&keyword=…`。
- 翻历史：`GET /conversations/{id}/messages?limit=100&direction=older&cursor=<上一页返回的游标>`。

### P9 绑定外部群

1. 数据源需人工扫码授权（`/connector-cli-auth/{tool_key}/start` → 用户扫码 → status 轮询）后 `POST /connector-configs`。
2. `POST /external-im/chats {"config_id":"…","tool_key":"feishu_cli_chat","external_chat_id":"…","chat_name":"…"}`（chat_name 建议必填，飞书留空会显示技术 ID）。
3. 注意：重复绑定会改名覆盖；钉钉每次绑定往真实群发 OS-ID；删除数据源会删掉外部群会话。

### P10 环境与清理

- 测试消息不要发到真实群（如 1668 部门群）。
- 删除测试数据：待办 `DELETE /todos/{id}`、文件 `DELETE /productions/{id}`、文件夹 `DELETE /spaces/{id}`、项目 `DELETE /projects/{id}?keep_space=false&keep_group=false`、AI 同事 `DELETE /agents/{id}`、群 `POST /conversations/{id}/disband {}`。

---

## 附录 A：UI 自动化要点（Playwright）

- 窗口：`.ds-window[data-app-id="message|assistant|space|project|organization|meeting|app-center|sticky-notes|cloud-doc"]`；窗口可能处于 minimized 或被 `transform: translateX(100vw)` 移出屏幕，先点 Dock 恢复，再重置 style。
- Dock：`nav[aria-label="应用 Dock"]` 内按钮 aria-label：打开启动台、应用中心、文件夹、消息、AI 同事、项目、任务管理器、系统设置、回收站。
- 新手引导（driver.js）会把窗口 pointer-events 置为 none，每次登录后先清除：

```js
document.querySelectorAll('.driver-popover-close-btn,.driver-popover-done-btn').forEach(b=>b.click());
document.querySelector('.driver-overlay')?.remove();
document.body.classList.remove('driver-active','driver-fade');
```

- 编辑器：`.tiptap.ProseMirror`（contenteditable）。@ 候选是 `role=tooltip` 里的按钮，名如「Z @Zleap部门成员B」；要用真实按键输入 `@` 才会弹出。
- 会话面板：按钮 aria-label「打开会话面板」；抽屉 `.message-side-drawer`；关闭点 `.ant-drawer-mask`。
- 输入区按钮 aria-label：开启新话题、引用 / 技能、发送附件、发起会议、表情、点击或按住空格说话、发送、移除引用。
- 文件输入：`.ds-window[data-app-id="message"] input[type=file]`，用 `setInputFiles` 绝对路径。
- 弹层：antd Modal（`.ant-modal-wrap`）、Popconfirm / Popover（注意 `.ant-popover-hidden`）、Dropdown（`[role=menuitem]`）。右键消息的菜单前几项是窗口管理菜单（平铺、切换窗口…），过滤掉再找业务项。
- 坐标点击兜底：遇到「element is not stable」或被遮挡，用 `boundingBox` + `page.mouse.click`。
- 页面会被重置为 about:blank 或整个浏览器被重开：单次脚本控制在 30 秒内，长等待拆成多次；token 不要只放 window 变量。
- 多账号：`browser_tabs({action:'new', isolatedContext:'<名字>'})` 每个上下文独立登录。
- 截图：在脚本里 `page.screenshot({path:'<绝对路径>'})`。
- 发版：出现「系统可能已更新，请刷新页面以加载最新版本」时刷新即可，已打开窗口会恢复（T88）。

## 附录 B：飞书缺陷提交规范（如 Agent 需要提交 bug）

- 清单 zleap-os-v1.0.1（`5e03d53f-3fcb-4672-ae53-c038681862ed`），默认分组（`fdb7c183-d91b-1d91-37a6-fc272b428cc8`）。
- 标题 `[模块][子类] 现象`，不写优先级；优先级只填字段。
- 默认负责人邓祥柏（`ou_3e14df78dd5239b0af80b9a0d1081f5a`）；其他：乐晓轩 `ou_fc7fbcccbbb050f903c2ec1aba0f40a6`、黄永丰 `ou_27215bdd4703cc50ad9703d973de7592`、陈予浠 `ou_f76af3445fea8b99961eb47b82ed6fe1`。外部群聊 / 数据源相关指给陈予浠并附原因分析和修复建议；钉钉相关指给黄永丰。
- 新提交的缺陷「任务进度」一律设为「开发中」。
- 字段 guid：

| 字段 | guid | 选项 |
|---|---|---|
| 优先级 | 879e8fa7-3571-49a0-b3a7-8057273858ab | 高 d7aff674-0ef8-6397-9108-fb260e21bde9 / 中 6238286f-b2e2-5ab8-e902-a3bb9dc242b0 / 低 9de7ca79-281c-0b3b-75d6-847a8c69a330 |
| 任务进度 | 3efbbeb4-96a8-4db2-8f88-7799ca04b78a | 开发中 40299bda-6cd6-4e8f-8428-96ecb7ea6f58 / 开发完成 6839fa73-9b70-453b-a5a2-14e9b5a8eb5b / 回归未过 a60f7107-1df3-43d8-a8f7-106628188d54 / 测试通过 eceb6695-1a66-4849-b35f-d7e6c92de26b |

- 判定规则：校验类问题，前端或后端只要有一方做了限制就算正常，不记缺陷。
- 回归：通过 → 测试通过，未过 → 回归未过，并写评论说明依据。
- 筛选任务的顺序：清单 → 默认分组（`GET /task/v2/sections?resource_type=tasklist&resource_id=<清单>`）→ 分组任务（`GET /task/v2/sections/<sec>/tasks`，按 members 过滤负责人）→ 只对命中项查详情读自定义字段。
- 接口：建任务 `POST /open-apis/task/v2/tasks?user_id_type=open_id`；改字段 `PATCH /task/v2/tasks/<guid>`（`{task:{custom_fields:[…]},update_fields:['custom_fields']}`）；评论 `POST /task/v2/comments`；附件 `POST /task/v2/attachments/upload`（multipart）。
- 授权：用 user token（tenant token 没有 task 权限）。应用 cli_aabb89d590395cd2 的凭据在 `outputs/.lark/app.json`；refresh_token 每次刷新都会轮换，刷新后必须先保存新的再做其他调用。该应用 2026-11 月度 API 配额已用完（99991403），需等 12 月或新建应用。

## 附录 C：会话时间线与用户决策记录

| 日期 | 用户请求 / 决策 | 产出 |
|---|---|---|
| 11-06 | 测消息 app：单聊、群聊、群管理、游客、助手、通讯录；不懂的逻辑先问 | T01–T29，B1–B7 |
| 11-06 | 测应用中心 58 个应用 | `zleap-apps-test/应用中心测试报告-20261106.md` |
| 11-06～10 | 回答评审批注；B1 回归；补测未覆盖项和简易模式 | T30–T88，B8–B16 |
| 11-10 | 外部群聊数据源在「文件夹 → 数据源接入」配置；要求想更多场景全面覆盖 | E01–E39 用例；飞书链路，B17–B29 |
| 11-11 | 钉钉链路；钉钉缺陷全部给黄永丰，进度开发中；图片消息文字问题单独提交 | 钉钉 T1–T7 |
| 11-11 | 用 lark-cli 授权，由我提交 bug；标题不写优先级、默认分组、按指定负责人 | B4–B29 共 21 条提交 |
| 11-11 | 待确认逻辑定性：1 是 bug；2/4/5 后期讨论；3 重新入群可见全部历史；6 是 bug | 报告第三节 |
| 11-11 | 测企微；后「企微先放一下」 | 企微部分结论（未提交） |
| 11-12 | 补测未覆盖功能（一类）、角色组合（二类）；W/V 8 条提交；新手引导不提交 | W01–W35、V01–V15 |
| 11-12～13 | 回归「开发完成」任务：B 系列 + 消息 App 相关；改进度 + 写评论；B10 换无数据源账号；B5 走完整链路；d367 测 2000 字；7168 算通过；03da/58fc/9364 用户自验；7e50 按通过并更正附注 | 两份回归结果 |
| 11-13 | 只扫默认分组 → 负责人邓祥柏 → 进度开发完成；W-2 转让群主点击穿透 | 回归清单-邓祥柏 |
| 11-13 | 继续补未覆盖（三类）；成员A 被移除，可自建账号 | 新建成员C；C3-01～21；3 条新缺陷 |
| 11-16 | 管理员入口在「查看全部 → ···」；@标记、同名副本两条提交；d2750286 改测试通过 | 67e4ea97、a26388a8 |
| 11-16 | 继续补未覆盖（四类）；校验类前后端一方限制即正常 | C4-01～24 |
| 11-16 | 新缺陷进度一律「开发中」；飞书配额用完，改为输出给用户手动提交 | 引用不展示（已手动建，后发现已修复） |
| 11-16 | 深测引用文件与技能（五类） | R-01～11、S-01～08 |
| 11-17 | 引用 chip 点不开算 bug，输出信息；整理本手册 | 本文件 |

## 附录 D：相关文件

| 文件 | 内容 |
|---|---|
| `消息app测试报告-20261106.md` | 主报告：T01–T92、W01–W35、V01–V15、B1–B29、外部群聊飞书 / 钉钉链路 |
| `外部群聊测试用例-飞书钉钉.md` | E01–E39 用例 |
| `补测结果-三类-20261113.md` | 邀请 / 管理员 / @ / 免打扰 / 多端 / 文件 / 便签 / 桌面 |
| `补测结果-四类-20261116.md` | 会话内搜索、引用 / 技能入口、草稿、渲染、资料卡、快捷键、群名校验、通知 |
| `补测结果-五类-引用与技能-20261116.md` | 引用文件与会话技能深测 |
| `文件夹app测试报告-20261117.md` | 文件夹 app 完整功能逻辑、接口、权限模型与测试结果 |
| `回归结果-B系列-20261112.md`、`回归结果-消息App相关-20261113.md`、`回归清单-邓祥柏-20261113.md` | 回归 |
| `_compact_summaries.md` | 会话 3 次压缩时自动生成的摘要原文（含压缩前的请求、错误与修复记录） |
| `evidence/` | 全部截图证据（文件夹相关：x1-folder、regress-7e50-*、wx-01/03-folder、x11-my-ds、x1-ds-square） |
| `../.lark/submitted.md` | 飞书任务 guid 对照 |
