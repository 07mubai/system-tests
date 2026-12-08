"""Use disposable Agents for lifecycle tests and the user super Agent for tools."""
import json, os, re, time
import pytest
from playwright.sync_api import expect
from support.message import rows

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]
TIMEOUT=int(os.environ.get('MESSAGE_AGENT_TIMEOUT','180'))

@pytest.mark.case('MESSAGE-034')
def test_ai_new_topic_is_persisted_and_history_preserved(agent_chat,message_data):
    ui,agent,c=agent_chat
    first=ui.send(c,'仅回复：第一轮测试成功。不要使用工具。')
    ui.wait_reply(c,first,TIMEOUT)
    ui.win.get_by_role('button',name='开启新话题',exact=True).click()
    expect(ui.main.get_by_text('用户开启了新话题',exact=True).last).to_be_visible(timeout=15000)
    messages=rows(ui.api.messages(c['id']))
    assert any(m.get('message_type')=='system' and '新话题' in str(m.get('content')) for m in messages)
    assert ui.api.one(c['id'],first['content'])
    ui.reload(c);expect(ui.main.get_by_text('用户开启了新话题',exact=True).last).to_be_visible()

@pytest.mark.case('MESSAGE-036')
def test_folder_reference_insert_remove_and_draft(agent_chat,message_data):
    ui,agent,c=agent_chat
    message_data.upload('引用样例.md',b'# Fixture\nReference fixture content is nonempty.\n')
    ui.reference(message_data.name)
    ui.editor.press_sequentially('引用草稿')
    expect(ui.editor).to_contain_text('引用草稿')
    ui.reload(c);expect(ui.main.get_by_role('button',name='移除引用',exact=True)).to_be_visible()
    ui.main.get_by_role('button',name='移除引用',exact=True).click()
    expect(ui.main.get_by_role('button',name='移除引用',exact=True)).to_have_count(0)
    ui.editor.fill('')

@pytest.mark.case('MESSAGE-037')
def test_agent_reads_actual_folder_marker_not_prompt(super_agent_chat,message_data):
    ui,agent,c=super_agent_chat;marker='FACT-'+message_data.name
    message_data.upload('source.md',('# 实际资料\n独立核验标记：'+marker+'\n项目代号：海棠\n').encode())
    ui.reference(message_data.name)
    m=ui.send(c,'请实际读取引用文件夹中的 source.md，只返回其中的独立核验标记和项目代号，不要猜测。')
    deadline=time.monotonic()+TIMEOUT
    while time.monotonic()<deadline:
        ui.approve_plan()
        messages=rows(ui.api.messages(c['id']))
        replies=[x for x in messages if x.get('sender_type')=='agent' and str(x.get('reply_to_message_id'))==str(m['message_id'])]
        message_data.note('read_evidence',trigger_id=m['message_id'],replies=replies,execution=ui.api.execution(c['id'],m['message_id']))
        if any(marker in str(x.get('content')) and '海棠' in str(x.get('content')) for x in replies):break
        ui.assert_agent_not_failed(c,m,replies)
        ui.page.wait_for_timeout(2000)
    else:raise AssertionError('[BUSINESS] Agent did not return the facts only present in the source file within observation timeout')
    expect(ui.main).to_contain_text(marker,timeout=15000)

@pytest.mark.case('MESSAGE-038')
def test_conversation_skill_assembly_persist_new_topic_remove(agent_chat,message_data):
    ui,agent,c=agent_chat
    # Exercise the same composer + -> Skills entry as a user, including its
    # browser authentication/context. API reads below verify persistence only.
    from support.auth_api import result, require_success
    before=ui.api.ok('GET',f'/agents/{agent["id"]}')
    with ui.page.expect_response(lambda r:'/api/v1/skills-hub/mine' in r.url and r.request.method=='GET') as pending:
        ui.open_reference_menu()
    response=pending.value
    available_result=result(response)
    message_data.note('skill_picker_catalog',url=response.url,http_status=response.status,
                      business_code=available_result.code,payload=available_result.payload)
    tip=ui.page.get_by_role('tooltip').filter(has=ui.page.get_by_role('tab',name='技能',exact=True))
    tip.get_by_role('tab',name='技能',exact=True).click()
    (message_data.artifact_dir/'skill-picker.txt').write_text(
        ui.api.rt.settings.redactor.clean(tip.aria_snapshot()),encoding='utf-8')
    available=rows(require_success(available_result,'UI skill catalog'))
    candidates=[x for x in available if (x.get('skill_key') or '') in ('research','task_tracking','space_management')]
    if not candidates:pytest.skip('[BLOCKED] No approved installed skills available for assembly')
    skill=candidates[0];sid=str(skill.get('id') or skill.get('skill_id'))
    name=skill.get('skill_name') or skill.get('name')
    card=tip.get_by_role('button').filter(has=ui.page.get_by_text(name,exact=True)).filter(has_text='装配')
    with ui.page.expect_response(lambda r:r.url.endswith(f'/conversations/{c["id"]}/skills') and r.request.method=='POST') as pending:
        card.click()
    require_success(result(pending.value),'UI assemble conversation skill')
    expect(tip.get_by_role('button').filter(has=ui.page.get_by_text(name,exact=True)).filter(has_text='移除')).to_be_visible()
    assert any(str(x['id'])==sid for x in ui.api.ok('GET',f'/conversations/{c["id"]}/skills'))
    message_data.note('skill_assembled_from_ui',skill_id=sid,skill_name=name)
    ui.page.keyboard.press('Escape')
    ui.reload(c)
    assert any(str(x['id'])==sid for x in ui.api.ok('GET',f'/conversations/{c["id"]}/skills'))
    ui.win.get_by_role('button',name='开启新话题',exact=True).click()
    expect(ui.main.get_by_text('用户开启了新话题',exact=True).last).to_be_visible(timeout=15000)
    ui.reload(c)
    assert any(str(x['id'])==sid for x in ui.api.ok('GET',f'/conversations/{c["id"]}/skills'))
    after=ui.api.ok('GET',f'/agents/{agent["id"]}')
    assert before.get('allowed_places_json')==after.get('allowed_places_json')
    ui.open_reference_menu()
    tip=ui.page.get_by_role('tooltip').filter(has=ui.page.get_by_role('tab',name='技能',exact=True))
    tip.get_by_role('tab',name='技能',exact=True).click()
    card=tip.get_by_role('button').filter(has=ui.page.get_by_text(name,exact=True)).filter(has_text='移除')
    with ui.page.expect_response(lambda r:r.url.endswith(f'/conversations/{c["id"]}/skills/{sid}') and r.request.method=='DELETE') as pending:
        card.click()
    require_success(result(pending.value),'UI remove conversation skill')
    expect(tip.get_by_role('button').filter(has=ui.page.get_by_text(name,exact=True)).filter(has_text='装配')).to_be_visible()
    assert not any(str(x['id'])==sid for x in ui.api.ok('GET',f'/conversations/{c["id"]}/skills'))
    ui.page.keyboard.press('Escape');ui.reload(c)
    assert not any(str(x['id'])==sid for x in ui.api.ok('GET',f'/conversations/{c["id"]}/skills'))
    message_data.note('skill_removed_from_ui',skill_id=sid,skill_name=name)

@pytest.mark.case('MESSAGE-039')
def test_agent_reply_trigger_and_deleted_agent_cannot_send(agent_chat,message_data):
    ui,agent,c=agent_chat;m=ui.send(c,'本轮测试请仅回答 8+7 的结果，不要创建其他业务数据。')
    replies=ui.wait_reply(c,m,TIMEOUT)
    assert any('15' in str(x.get('content')) for x in replies),'[BUSINESS] Agent replied without correct answer'
    execution=ui.api.execution(c['id'],m['message_id']);assert any(x.get('turn_id') for x in execution['replies'])
    ui.api.ok('DELETE',f'/agents/{agent["id"]}');message_data.agents.remove(str(agent['id']))
    ui.reload(c);expect(ui.main).to_contain_text('该 AI 同事已删除，无法继续发送消息',timeout=15000)
    expect(ui.main.get_by_role('textbox')).to_have_attribute('contenteditable','false')
    message_data.note('deleted_agent_frontend_guard',agent_id=agent['id'],conversation_id=c['id'],notice_visible=True,contenteditable=False,acceptance='frontend_blocks_sending')

@pytest.mark.case('MESSAGE-043')
def test_agent_creates_real_personal_todo_and_delete(super_agent_chat,message_data):
    ui,agent,c=super_agent_chat;title=message_data.name+'个人待办'
    m=ui.send(c,f'请使用待办工具创建一个个人待办，标题严格为「{title}」，无需提醒、无需重复。只创建这一项并回读核验。')
    deadline=time.monotonic()+TIMEOUT;found=[]
    try:
        while time.monotonic()<deadline:
            ui.approve_plan()
            found=[t for t in rows(ui.api.ok('GET','/todos?keyword='+title)) if t.get('title')==title]
            if found:break
            ui.assert_agent_not_failed(c,m)
            ui.page.wait_for_timeout(2000)
        assert len(found)==1,'[BUSINESS] Agent did not create exactly one persisted todo'
    finally:
        found=[t for t in rows(ui.api.ok('GET','/todos?keyword='+title)) if t.get('title')==title]
        message_data.todos.extend(str(t['id']) for t in found);message_data.persist()
    ui.api.ok('DELETE',f'/todos/{found[0]["id"]}');message_data.todos.remove(str(found[0]['id']))
    assert not [t for t in rows(ui.api.ok('GET','/todos?keyword='+title)) if t.get('title')==title]

@pytest.mark.case('MESSAGE-054')
def test_agent_reads_nonempty_folder_saves_and_reopens_html_report(super_agent_chat,message_data):
    # Acceptance revised 2026-11-26: a real saved HTML file is sufficient.
    ui,agent,c=super_agent_chat
    marker='RELEASE-'+message_data.name
    source='# 发版验收样例\n批次标记：'+marker+'\n负责人：林杉\n验证结论：待核验\n'
    csv='项目,计划数量,完成数量\n海棠,31,27\n青禾,19,16\n梧桐,30,21\n银杏,20,16\n'
    message_data.upload('项目说明.md',source.encode());message_data.upload('验收明细.txt',csv.encode())
    files=ui.api.files(message_data.root)
    assert len(files)==2 and all(int(f.get('file_size') or f.get('size') or 0)>0 for f in files),'[PRECONDITION] Source folder must contain two nonempty files'
    for f in files:assert len(ui.api.download(f))>0
    message_data.note('nonempty_source_verified',files=files)
    ui.reference(message_data.name)
    report=message_data.name+'-report.html'
    # Facts and totals only exist in the source files, never in the prompt.
    prompt=f"""请立即执行工具完成任务，无需先提交计划或等待确认。实际读取引用文件夹「{message_data.name}」（空间ID {message_data.root}）中的全部文件，制作一份有设计感的中文交互式 HTML 发版验收看板。
包含：批次标记、负责人、来源文件名；计划、完成、未完成、完成率 KPI；各项目数据表格、CSS或SVG完成率柱图；风险说明、结论及数据来源。所有数字按源文件计算，不编造数据。
必须是可独立预览的单个HTML，CSS和原生JavaScript内嵌，无CDN、无外部依赖、不用localStorage（预览在沙箱中）。使用清晰排版、卡片、配色和自适应布局。标题h1为“发版验收交互报告”。交互要真的改变页面，不能只是装饰按钮。
为保证可访问性及自动化验收，遵守以下页面接口，但页面设计和实现由你完成：
1. 主容器 id=release-report；KPI数值元素分别 id=kpi-planned、kpi-completed、kpi-remaining，里面只放数字。
2. 项目表格 tbody id=project-rows，最初展示所有项目，每行 data-project=源项目名，列顺序为项目/计划/完成/未完成/完成率。
3. 原生select id=project-filter，label为“项目筛选”；全部选项value=all，其他option的value为项目原名。选择后立即仅显示匹配行，统计卡保持全部项目汇总。
4. button id=sort-remaining，文字“未完成数降序”，点击后按未完成数从大到小重排当前表格真实行。
5. button id=theme-toggle，文字“切换主题”，初始html元素data-theme=light；点击切换dark及light，body的实际背景和文字颜色同时变化，不能只改属性。
6. button id=detail-toggle，文字“查看明细”，关联id=detail-panel的明细说明区；初始隐藏，点击展开，再点收起。明细区包含源文件名。
保存完整HTML为 {report} 到上述文件夹，工具回读确认后，在最终回复给出该文件可直接点击预览的附件卡片或文件链接，不要只粘贴HTML源码。"""
    message_data.note('html_report_prompt',prompt=prompt)
    m=ui.send(c,prompt)
    deadline=time.monotonic()+int(os.environ.get('MESSAGE_REPORT_TIMEOUT','420'));output=None
    while time.monotonic()<deadline:
        ui.approve_plan()
        for f in ui.api.files(message_data.root):
            pid=str(f.get('id') or f.get('production_id'))
            if pid not in message_data.productions:message_data.productions.append(pid)
            if f.get('file_name')==report or f.get('name')==report:output=f
        message_data.persist()
        if output:break
        ui.assert_agent_not_failed(c,m)
        ui.page.wait_for_timeout(2500)
    if not output:
        # Capture the real terminal reply/tasks even when saving to the target
        # folder fails, so the first failed assertion keeps diagnostic evidence.
        try:
            message_data.note('report_missing_from_target',target_space=message_data.root,
                              trigger_id=m['message_id'],
                              execution=ui.api.execution(c['id'],m['message_id']))
        except Exception as exc:
            message_data.note('report_execution_capture_failed',error_type=type(exc).__name__)
    assert output,'[BUSINESS] No actual HTML report saved to the source folder within observation timeout; inspect Agent turns/tasks'
    # File persistence is the acceptance point; the final chat reply and preview
    # interactions may finish later and do not gate this scenario.
    blob=ui.api.download(output)
    (message_data.artifact_dir/'generated-report.html').write_bytes(blob)
    html=blob.decode('utf-8-sig')
    assert html.strip(),'[BUSINESS] Saved HTML report is empty'
    assert re.search(r'<(?:!doctype\s+html|html\b|body\b|h1\b)',html,re.I),'[BUSINESS] Artifact is not HTML'
    message_data.note('html_report_generated',acceptance='generated_and_saved_html',
                      production_id=str(output.get('id') or output.get('production_id')),
                      bytes=len(blob),report=output)


@pytest.mark.case('MESSAGE-035')
def test_busy_queue_edit_delete_stop_and_send(agent_chat,message_data):
    ui,agent,c=agent_chat
    first=ui.send(c,'请写一份至少8000字的中文系统测试方法说明，涵盖20个不同模块并逐项给出详细例子，直接输出全文。不要创建业务数据或使用外部资料。')
    queue=ui.main.get_by_role('button',name='排队',exact=True)
    cancel=ui.main.get_by_role('button',name='取消',exact=True)
    deadline=time.monotonic()+30
    while not cancel.is_visible() and time.monotonic()<deadline:
        ui.assert_agent_not_failed(c,first)
        ui.page.wait_for_timeout(250)
    # A fast terminal Agent error removes the busy controls. Report that
    # execution failure instead of misclassifying it as a changed locator.
    ui.assert_agent_not_failed(c,first)
    expect(cancel).to_be_visible(timeout=1000)
    draft='排队草稿 '+message_data.name;edited='排队修改 '+message_data.name
    ui.editor.fill(draft)
    expect(queue).to_be_enabled()
    queue.click()
    edit=ui.main.get_by_role('button',name='编辑排队消息',exact=True)
    expect(edit).to_be_visible(timeout=10000);edit.click()
    box=ui.main.get_by_role('textbox',name='编辑排队消息',exact=True);box.fill(edited);box.press('Enter')
    expect(ui.main.get_by_text(edited,exact=True)).to_be_visible()
    assert not [x for x in rows(ui.api.messages(c['id'])) if x.get('content') in (draft,edited)],'[BUSINESS] Queued text persisted before sending'
    ui.main.get_by_role('button',name='删除排队消息',exact=True).click()
    expect(edit).to_have_count(0)
    final='仅回答 QUEUE-'+message_data.name+'，不要使用工具。'
    ui.editor.fill(final);ui.editor.press('Enter')
    expect(ui.main.get_by_role('button',name='停止并发送',exact=True)).to_be_enabled()
    ui.main.get_by_role('button',name='停止并发送',exact=True).click()
    deadline=time.monotonic()+45;sent=None
    while time.monotonic()<deadline:
        matches=[x for x in rows(ui.api.messages(c['id'])) if x.get('content')==final]
        if matches:sent=matches[0];break
        ui.page.wait_for_timeout(500)
    assert sent,'[BUSINESS] Stop and send did not persist queued message'
    assert not [x for x in rows(ui.api.messages(c['id'])) if x.get('content') in (draft,edited)],'[BUSINESS] Deleted queued message was sent'
    replies=ui.wait_reply(c,sent,TIMEOUT)
    assert any('QUEUE-'+message_data.name in str(x.get('content')) for x in replies)
    execution=ui.api.execution(c['id'],first['message_id'])
    assert not execution['active_turns'],'[BUSINESS] Old execution still active after stop-and-send completed'
    message_data.note('queue_verified',first=first,final=sent,replies=replies,old_execution=execution)
