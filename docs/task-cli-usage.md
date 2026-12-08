# task-cli 安装与任务同步

- 文档：https://os-dev.zleap.com/docs/task-cli/
- 目标：https://beta.zexrtq.com/
- CLI：C:\Users\13595\bin\zleap-task.exe
- 版本：0.1.0，构建25ddb174324b6052fdb61a1e7e0ef0ab99151cf9。
- Windows amd64独立程序，无额外运行时依赖；二进制与压缩包均已校验SHA256，详见task-cli-install.json。
- 已加入用户Path，新终端可直接运行zleap-task。当前CLI通过官方授权流程登录指定账号；凭据由CLI自身管理，不写入项目。

## Bug 提交执行流程（2026-11-24 起）

### 默认字段

- 所有新 bug 的「任务进度」默认设为 **开发中**，创建时显式传入 `--status 开发中`。
- 消息 App 的 bug 默认指派给 **邓祥柏**，放入「消息」分组。当前登记目标为 https://beta.zexrtq.com/ → zleap-os v1.0（清单 ID 1）→ 消息（分组 ID 13）；已核验邓祥柏成员 ID 为 18。
- 成员 ID 仅适用于已核验的目标和清单。提交前通过 `tasklist members` 核实姓名对应的成员；更换目标或清单时重新解析，不能跨环境复用 ID。
- CLI 自带的 `+bug` 默认状态是「待开发」，因此每次必须显式传入「开发中」。其他 App 的负责人按用户要求或对应模块规则确定。

### 执行步骤

1. 核对登记目标、任务清单、App 分组，通过 `tasklist fields 1` 确认存在「开发中」选项，通过 `tasklist members 1` 确认负责人。
2. 搜索用例编号与缺陷现象，检查是否已有工单。同一问题合并证据、复用原任务，避免重复创建；已完成或已验收的历史任务不因新 bug 默认值而自动退回开发中。
3. 准备 Markdown 描述，包含复现步骤、期望结果、实际结果、测试环境、账号角色和保留的复现数据 ID。区分自动化证据与用户实测补充。附件脱敏，失败复现数据保留供回归，审计数据允许平台留存。
4. 构造创建命令：所有新 bug 均带 `--status 开发中`；消息 App 另带 `--group 13 --assignee 18`（当前目标已核验）。使用相同参数加 `--dry-run` 检查字段，再执行一次实际创建。
5. 写操作遇到网络错误或结果不确定时，先查询、回读并核对是否已创建或更新，不能自动重试写入。
6. 创建后使用 `get <任务ID>` 回读，确认标题、清单、分组、描述、附件，以及 `status=开发中`；消息 App 还需确认负责人包含邓祥柏（ID 18）。回读负责人为对象数组，核验其 `id` / `name` 字段。
7. 将描述、创建或更新回执、回读结果保存在 `task-sync/<日期-用例编号>/`，去除附件临时签名 URL 参数，并在模块验收文档记录任务 ID。历史创建回执保留原样，后续字段调整另存回执。

消息 App 新 bug 创建示例（替换标题、描述文件与附件路径）：

```powershell
zleap-task +bug --target https://beta.zexrtq.com --list 1 --group 13 --title "MESSAGE-XXX 具体缺陷标题" --from-file "bug-description.md" --priority 中 --status 开发中 --assignee 18 --attach "evidence.png" --dry-run
```

检查预览后，去掉 `--dry-run` 执行创建，再运行 `zleap-task get <返回的任务ID> --target https://beta.zexrtq.com` 核验。

### 已有工单对齐结果

2026-11-24 已回读确认任务 **50（MESSAGE-036）**、**51（MESSAGE-017 / MESSAGE-013）** 的任务进度均为「开发中」，负责人均为邓祥柏。各自目录内的 `defaults-verified-task.json` 为本次核验记录，字段更新回执单独保存。

## 拉取全部任务

在项目目录运行：

```powershell
$env:PYTHONUTF8='1'
.\.venv\Scripts\python.exe scripts\export_tasklist.py --target https://beta.zexrtq.com --list-id 1 --output task-sync\manual-export
```

导出所有状态任务，检查分页和唯一ID数量与total一致，生成tasks.json、tasks.md及字段/分组/原始分页结果。同步目录含业务任务描述，请按团队资料保管；导出会移除附件临时签名URL参数。

## 2026-11-19 提交结果

- 任务清单：zleap-os v1.0（ID1）；分组：文件夹（ID11）。
- 创建前7条，创建后8条；完整导出见task-sync/20261119-zleap-os-v1.0/before与after。
- FOLDER-023已提交任务18，状态待开发、优先级中，三个证据附件经回读确认。
- 本次仅登记历史测试环境缺陷，未执行正式环境业务测试。
