# 新手引导处理与 FOLDER-015 排查

更新：2026-11-19。环境：https://os-beta.zleap.com/，发版前测试。

## 当前结论

用户授权测试账号先安装所需应用后，已安装 Gridcraft 表格工坊和 Wordcraft 写作工坊，文件处理器均注册成功。FOLDER-015 已通过，FOLDER-025 在安装后的回归也通过。此前没有可选应用属于测试前置未准备；仅有 Gridcraft 时它成为系统默认，再次选择它不会启用保存按钮，符合产品的无变化判定。这两种情况不登记为产品缺陷。

## 已落地的代码

- `support/onboarding.py` 注册 Playwright locator handler，在引导阻挡交互时点击真实按钮：优先“跳过”，单步引导点击“我知道了”，其余使用引导关闭按钮。
- `support/folder.py` 统一注册引导处理；文件夹 fixture 和接收方会话记录实际关闭动作。
- `support/app_prerequisites.py` 查询已安装应用，缺失时按 app_key 精确查应用目录、核对 manifest 和可用运行时，经真实安装 API 安装后轮询安装记录及文件处理器。已有应用直接复用。应用作为账号测试依赖保留，业务数据独立清理。
- FOLDER-015 准备 Gridcraft 和 Wordcraft 两个 TXT 候选，选择与当前生效结果不同的处理器，真实 UI 保存，核对响应及 API 持久化，点击文件“打开”并核对所选应用窗口，finally 恢复原个人偏好并验证。
- FOLDER-025 显式选择“打开方式 → 云文档”，等待正文、关闭并下载核对未改动，验证最近使用、项目入口及接收方共享。安装应用改变系统默认处理器后，该用例仍能使用明确的编辑器验证自身目标。
- `tests/folder/conftest.py` 在首页搜索本次专用目录后进入，避免历史目录较多时，虚拟网格尚未渲染目标卡片导致前置等待超时。

引导实测为“编辑 / 预览切换”单步提示，只有“我知道了”。FOLDER-004 TXT 证据记录 `onboarding_dismissed`、`control=finish`。多步跳过和关闭兜底已实现，本轮未分别触发验证。

## 应用安装与默认设置证据

| 应用 | app_id | installation_id | TXT handler |
|---|---|---|---|
| Gridcraft 表格工坊 | 47 | 229 | artcraft.gridcraft.text-interchange |
| Wordcraft 写作工坊 | 44 | 232 | artcraft.wordcraft.interchange |

安装接口：`POST /api/v1/apps/{app_id}/install`，body 为相同 app_id 与 `space_id=0`。核验接口为 `/apps/installed?space_id=0` 和 `/apps/file-handlers?space_id=0`。

本轮原个人 TXT 偏好为空，安装后系统默认为 Wordcraft（priority=30）；选择 Gridcraft（priority=20）使默认结果发生变化。“保存默认应用”可点击，保存结果 app_id=47、handler_id 匹配，实际打开 Gridcraft 窗口。完成后删除本轮个人偏好并核验恢复为空。

## 最新执行结果

以下按每个用例最新结果汇总，来自多次定向运行：**9 个执行项通过，0 失败**。这不是一次完整模块执行。

| 用例 | 最新结果 | 证据来源 |
|---|---|---|
| FOLDER-004：六种文档新建、编辑、首次保存、下载及重开 | 6通过 | `runs/FOLDER-20261119-151344` |
| FOLDER-014：已有 TXT 编辑、保存、下载 | 通过 | `runs/FOLDER-20261119-151344` |
| FOLDER-015：默认应用切换、保存、持久化、实际打开及恢复 | 通过 | `runs/FOLDER-20261119-153429` |
| FOLDER-025：最近使用、项目入口、接收方与我共享 | 通过 | `runs/FOLDER-20261119-153348` |

`153348` 为 015/025 两项通过（17.13秒），其中 Wordcraft 缺失安装分支真实执行，Gridcraft 复用已有安装。`153429` 单独复跑015通过（8.61秒），两应用均复用已有安装，无重复安装请求，原偏好恢复成功。

中间运行 `153029` 两项在导航前置报错：目录已由API创建，但目标落在虚拟网格尚未渲染的部分。修正为通过UI搜索专用目录后，015/025同轮均通过。原始失败报告保留，不将此脚本定位问题登记为产品缺陷。

FOLDER-015 仅断言目标应用窗口可见，未核验应用内导入完成或编辑内容；原个人偏好非空时的恢复分支本轮未实际触发。FOLDER-025 项目分支只验证入口。Office重开限于iframe可见。FOLDER-023、027、028、029 本轮未重跑，历史失败状态继续保留，不生成全量通过结论。

## 数据清理

成功运行 `153348` 的目录13785/13786及其文件、`153429`的目录13787及其文件均已定向删除并清除回收站，cleanup.json 无异常，认证会话均撤销并核验。两应用作为用户授权的测试账号固定依赖保留。

历史失败复现数据和中间失败运行的数据继续保留，原始证据不覆盖。`153029`保留的13783/13784为空测试目录，失败在导航前置；`152554`保留的13782用于单候选无变化复现。审计数据允许平台留存。

## 本地定向运行

在 `C:/python/pytest-auto-sys` 的 PowerShell 执行：

```powershell
.\.venv\Scripts\python.exe run_tests.py --module folder --stage pre_release --target-url https://os-beta.zleap.com/ --case-id FOLDER-015 --case-id FOLDER-025
```

需要时再执行全部文件夹用例；本轮没有重跑完整40项。
