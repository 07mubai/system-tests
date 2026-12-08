# 2026-12-08 简易模式引用遮挡修复回归

环境：https://os-beta.zleap.com/；pre_release。

## 结果

MESSAGE-036 新增定向回归节点通过，耗时22.37秒。工作台持续展开，正常点击 + → 文件和文件夹 → 搜索本轮非空文件夹 → 引用 → 插入。验证引用出现，移除后再次插入，再次移除，退出简易模式。两次插入和两次移除均通过；未收起工作台、未强制点击、未修改产品DOM。

[本轮HTML报告](../runs/MESSAGE-REFERENCE-20261208-FIX-RETEST2/report.html)；同批次 results.json、cleanup.json、节点目录 simple-mode-reference-expanded.png 和 data.json 保存断言、截图和数据处理记录。成功文件夹已删除并清空回收站，测试session已撤销核验。

第一次批次 MESSAGE-REFERENCE-20261208-FIX-RETEST 已完成直接引用，但截图代码误用了不存在的 MessageData.dir，造成脚本失败。改为 artifact_dir 后上述第二批次通过；首次原始结果和数据保留，不记产品缺陷。

## 脚本调整

- tests/message/test_simple_mode.py：新增 test_simple_mode_reference_with_workbench_expanded（MESSAGE-036），后续message全量自动收集。
- CAD、Word、PPT三个原有节点移除“收起工作台 → 引用 → 恢复”的临时绕行，直接在工作台展开时插入引用，并验证展开按钮状态。
- 本次仅复测引用交互，未再次运行Office Agent打开链路或message全量；既有三项Canvas正文自动核验阻塞保持原结论。本次定向通过不代表整个消息模块发布门禁通过。
- 历史全量与定向报告保持原始统计；未操作已有失败任务，未提交或关闭工单。
