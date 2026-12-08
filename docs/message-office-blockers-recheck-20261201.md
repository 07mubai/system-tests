# MESSAGE-040 三项阻塞链路复测（2026-12-01）

环境：os-beta.zleap.com；账号别名test-user-03（普通用户），使用该用户的超级助手。执行既有test_simple_mode.py的DXF/DOCX/PPTX三个参数化节点，使用有界面的Chromium和Python Playwright，未使用computer use；未额外核验Windows前台焦点，不宣称该Skill额外的前台条件已验证。

执行链路：生成含唯一标记的真实格式文件→上传并核对源字节→简易模式引用非空文件夹→要求超级助手打开指定文件→核对编辑器加载→等待本轮Agent任务结束→退出简易模式并关闭应用→从文件夹用指定应用重新打开→再次核对编辑器加载→下载并比较源字节。

三个节点均走到源字节一致断言之后，随后因Canvas不能通过DOM读取文件名及正文，被原脚本记为BLOCKED。pytest结果为0通过、0失败、3阻塞，耗时185.58秒，进程正常结束。未改写原始结果。

|应用|打开、重开与源字节|独立截图复核|自动验收状态|
|---|---|---|---|
|CAD / DXF|检查完成|首次及重开均可见唯一标记和线段|仍阻塞：Canvas正文不可通过DOM读取|
|Word / DOCX|检查完成|首次及重开均可见唯一标记、中文标题及计划50项/完成43项|仍阻塞：Canvas正文不可通过DOM读取|
|PPT / PPTX|检查完成|首次及重开均可见唯一标记，但中文显示方框；页面提示缺少Arial/Calibri|仍阻塞，另保留中文显示异常观察|

截图由本轮逐张查看，详情见visual-review.json。CAD与Word截图复核正常，不等同于增加了可重复的自动正文断言。PPT显示方框的原因尚未隔离，不能仅由页面字体提示推断是本机还是远端字体、产品渲染或字体映射问题；不自动登记新缺陷。未执行此Skill额外的自主创作/导出等新场景。

原脚本的三个节点均为阻塞，专用文件夹与样例保留供回归（root_id 17489/17490/17491）；清理台账issues为空，本轮4条登录会话清理记录均为revoked_and_verified。未删除已有助手会话或会议记录。

[pytest报告](../runs/MESSAGE-040-RECHECK-20261201-A/report.html) · [机器结果](../runs/MESSAGE-040-RECHECK-20261201-A/results.json) · [截图复核](../runs/MESSAGE-040-RECHECK-20261201-A/visual-review.json) · [清理台账](../runs/MESSAGE-040-RECHECK-20261201-A/cleanup.json)

## cadcraft

Agent首次打开与文件夹重开截图均可见本轮文件名、OFFICE唯一标记和线段。

- [助手首次打开](../runs/MESSAGE-040-RECHECK-20261201-A/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_\cadcraft-agent-open.png)
- [文件夹重新打开](../runs/MESSAGE-040-RECHECK-20261201-A/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-cadcraft-dxf_\cadcraft-file-reopen.png)

## wordcraft

首次打开与文件夹重开均可见本轮OFFICE标记、系统测试样例及海棠项目：计划50项，完成43项。

- [助手首次打开](../runs/MESSAGE-040-RECHECK-20261201-A/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_\wordcraft-agent-open.png)
- [文件夹重新打开](../runs/MESSAGE-040-RECHECK-20261201-A/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-wordcraft-docx_\wordcraft-file-reopen.png)

## deckcraft

首次打开与重开均可见本轮OFFICE标记及数字50/43，但中文标题和正文显示方框；页面提示Arial和Calibri未安装。未据此确定字体缺失位置或产品根因。

- [助手首次打开](../runs/MESSAGE-040-RECHECK-20261201-A/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_\deckcraft-agent-open.png)
- [文件夹重新打开](../runs/MESSAGE-040-RECHECK-20261201-A/tests_message_test_simple_mode.py__test_simple_mode_agent_opens_office_file_and_reopens_chromium-deckcraft-pptx_\deckcraft-file-reopen.png)
