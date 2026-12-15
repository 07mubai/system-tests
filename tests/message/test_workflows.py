"""Message cross-app workflows; verify actual records behind each UI operation."""
import re, time, uuid
import pytest
from playwright.sync_api import expect
from support.auth_api import result, require_success
from support.message import rows
from tests.message.test_message_content import wait_for

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]


def open_setting(ui,panel,label):
    trigger=panel.get_by_role('button',name=label,exact=True)
    trigger.scroll_into_view_if_needed()
    trigger.click()
    box=ui.page.get_by_role('listbox',name=label,exact=True)
    try:
        expect(box).to_be_visible(timeout=2000)
    except AssertionError:
        # Opening is read-only. The component closes on scroll, including focus scroll.
        # Retry only if it is actually closed; never retry a submitted setting mutation.
        if trigger.get_attribute('aria-expanded')=='false':trigger.click()
        expect(box).to_be_visible(timeout=5000)
    return box


def response(ui, method, suffix, action):
    with ui.page.expect_response(lambda r:r.request.method==method and r.url.split('?')[0].endswith(suffix)) as pending:
        action()
    return require_success(result(pending.value),f'UI {method} {suffix}')


@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-042')
def test_task_list_create_assign_priority_comment_complete(message_clients,message_accounts,message_data):
    ui=message_clients[0];name=message_data.name;title='验收任务 '+name
    ui.navigate('任务')
    ui.win.get_by_role('button',name='新建任务清单',exact=True).first.click()
    dialog=ui.page.get_by_role('dialog',name='新建任务清单',exact=True)
    dialog.get_by_role('textbox',name='清单名称',exact=True).fill(name)
    created=response(ui,'POST','/bitable/bases/from-template',lambda:dialog.get_by_role('button',name=re.compile(r'^创\s*建$')).click())
    bid=str(created['base']['id']);tid=str(created['table']['id'])
    message_data.bases.append(bid);message_data.persist()
    workspace=ui.api.ok('GET','/bitable/tasks/workspace')
    tasklist=next(x for x in workspace['lists'] if str(x['id'])==tid)
    fields={x['semantic_role']:str(x['id']) for x in tasklist['fields'] if x.get('semantic_role')}
    ui.win.get_by_role('button',name='新建任务',exact=True).first.click()
    textbox=ui.win.get_by_role('textbox',name='任务标题',exact=True);textbox.fill(title)
    record=response(ui,'POST',f'/bitable/tables/{tid}/records',lambda:textbox.press('Enter'))
    rid=str(record['id']);message_data.note('task_created',base_id=bid,table_id=tid,record_id=rid)
    ui.win.get_by_role('button',name='查看任务详情 '+title,exact=True).click()
    detail=ui.page.get_by_role('dialog',name='任务详情',exact=True)
    detail.get_by_role('button',name='优先级',exact=True).click()
    response(ui,'PATCH',f'/bitable/records/{rid}/cells',lambda:ui.page.get_by_text('高',exact=True).last.click())
    detail.get_by_role('button',name='负责人',exact=True).click()
    detail.get_by_role('combobox').fill(message_accounts[1]['name'])
    ui.page.locator('.ant-select-dropdown:visible').get_by_text(message_accounts[1]['name'],exact=True).click()
    response(ui,'PATCH',f'/bitable/records/{rid}/cells',lambda:detail.get_by_role('heading',name='描述',exact=True).click())
    comment='任务评论 '+name
    detail.get_by_role('textbox',name='添加评论，让相关人员收到提醒',exact=True).fill(comment)
    response(ui,'POST',f'/bitable/records/{rid}/comments',lambda:detail.get_by_role('button',name='发送评论',exact=True).click())
    response(ui,'PATCH',f'/bitable/records/{rid}/cells',lambda:detail.get_by_role('button',name='完成任务',exact=True).click())
    actual=ui.api.ok('GET',f'/bitable/records/{rid}')
    assert actual['data'][fields['title']]==title and actual['data'][fields['done']] is True
    assert actual['data'][fields['priority']]=='high'
    assert [str(x) for x in actual['data'][fields['assignee']]]==[str(message_accounts[1]['account'].user_id)]
    comments=ui.api.ok('GET',f'/bitable/records/{rid}/comments')
    assert any(x.get('content')==comment for x in rows(comments))
    assert actual['comment_count']==1
    expect(detail.get_by_role('button',name='恢复任务',exact=True)).to_be_visible()
    detail.get_by_role('button',name='关闭',exact=True).click()
    ui.page.reload(wait_until='domcontentloaded');ui.launch();ui.navigate('任务')
    ui.win.get_by_role('button',name='查看任务详情 '+title,exact=True).click()
    expect(ui.page.get_by_role('dialog',name='任务详情',exact=True)).to_contain_text(comment)
    message_data.note('task_persistence_verified',record=actual,comments=comments)


@pytest.mark.case('MESSAGE-041')
def test_mention_notification_click_targets_owned_conversation(pair,message_accounts,message_data):
    a,b,g=pair
    away=message_data.group(message_accounts[1]['account'],g['name']+'away');b.open(away)
    text='通知跳转 '+g['name'];a.editor.fill('@')
    a.page.get_by_role('tooltip').get_by_role('button').filter(has_text=message_accounts[1]['name']).click()
    a.editor.press_sequentially(' '+text);a.editor.press('Enter')
    messages=wait_for(a,lambda:[m for m in rows(a.api.messages(g['id'])) if text in str(m.get('content'))],'Mention missing')
    mid=str(messages[0]['message_id'])
    notifications=wait_for(a,lambda:[n for n in rows(b.api.ok('GET','/notifications?limit=100')) if str((n.get('extra') or {}).get('message_id'))==mid],'Mention notification missing')
    item=notifications[0];message_data.note('notification_before',notification=item)
    b.page.get_by_role('button',name=re.compile('打开通知')).click()
    center=b.page.get_by_role('dialog',name=re.compile(r'^通知(?:中心)?$'))
    row=center.get_by_role('button').filter(has_text=g['name'])
    expect(row).to_have_count(1);row.click()
    expect(b.main.get_by_role('button',name='打开会话面板',exact=True).first).to_contain_text(g['name'])
    expect(b.main).to_contain_text(text)
    observed=wait_for(b,lambda:[n for n in rows(b.api.ok('GET','/notifications?limit=100')) if str(n['notification_id'])==str(item['notification_id']) and n.get('read_flag')==1],'Activated notification remains unread')
    message_data.note('notification_after_click',notification=observed)


@pytest.mark.case('MESSAGE-047')
def test_copy_message_to_sticky_note_open_and_reopen(pair,message_data):
    ui,_,g=pair;text='便签完整内容 '+g['name'];m=ui.send(g,text)
    apps=ui.api.ok('GET','/apps/installed?space_id=0')
    if not any(x.get('app_key')=='sticky-notes' for x in apps):
        catalog=rows(ui.api.ok('GET','/apps?page=1&page_size=100'))
        app=next(x for x in catalog if x.get('app_key')=='sticky-notes')
        ui.api.ok('POST',f'/apps/{app["id"]}/install',{'app_id':str(app['id']),'space_id':0})
        message_data.note('prerequisite_installed',app_key='sticky-notes',retained=True)
    copied=response(ui,'POST','/sticky-notes/copy-message',lambda:ui.menu(text,'添加到便签'))
    message_data.note('sticky_copy_response',response=copied)
    notes=ui.api.ok('GET','/sticky-notes/notes?status=all&limit=100')['items']
    matching=[n for n in notes if str((n.get('source') or {}).get('message_id'))==str(m['message_id'])]
    # Source linkage may be returned by copy-message even if omitted from list rows.
    if not matching:
        matching=[n for n in notes if n.get('preview')==text]
    assert len(matching)==1,'[BUSINESS] Copied message not found exactly once in actual sticky notes'
    nid=str(matching[0]['id']);message_data.sticky_notes.append(nid);message_data.persist()
    actual=ui.api.ok('GET',f'/sticky-notes/notes/{nid}')
    assert actual['content']==text
    for attempt in range(2):
        ui.page.get_by_role('button',name='打开启动台',exact=True).click()
        ui.page.get_by_role('dialog',name='启动台',exact=True).get_by_role('button',name='便签',exact=True).click()
        windows=ui.page.locator('.ds-window[data-app-id="sticky-notes"]')
        windows.first.get_by_role('button').filter(has_text=text).first.click()
        expect(windows.last.get_by_role('textbox',name='随手记点什么…',exact=True)).to_have_value(text)
        windows.last.get_by_role('button',name='关闭',exact=True).first.click()
        if attempt==0:windows.first.get_by_role('button',name='关闭',exact=True).first.click()
    message_data.note('sticky_note_verified',note=actual,copy_result=copied)


@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-045')
def test_meeting_invite_listener_transcript_end_and_minutes(agent_chat,message_accounts,message_data):
    ui,agent,_=agent_chat
    group=message_data.group(message_accounts[1]['account'],agents=[agent['id']]);ui.open(group)
    created=response(ui,'POST','/meetings',lambda:ui.win.get_by_role('button',name='发起会议',exact=True).click())
    mid=str(created['id']);message_data.meetings.append(mid);message_data.persist()
    meeting=ui.page.locator('.ds-window[data-app-id="meeting"]').last
    expect(meeting).to_be_visible(timeout=20000);expect(meeting).to_contain_text(str(created['meeting_no']))
    cards=wait_for(ui,lambda:[m for m in rows(ui.api.messages(group['id'])) if m.get('message_type')=='card' and str(created['meeting_no']) in str(m.get('content'))],'Meeting invite missing')
    assert any(str(mid) in str(m.get('content')) for m in cards)
    detail=ui.api.ok('GET',f'/meetings/{mid}')
    assert detail['status']=='ongoing' and detail['is_member'] is True
    expect(meeting.get_by_role('status').first).to_contain_text('旁听',timeout=20000)
    material='会议验收 '+message_data.name+'。海棠项目共50项，已完成43项，剩余7项。负责人林杉，下周二跟进。'
    # Deterministic transcript fixture uses the same host ingestion API as speech recognition.
    ingested=ui.api.ok('POST',f'/meetings/{mid}/records',{'records':[{'kind':'transcript','text':material,'is_final':True,'seq':1}]})
    records=ui.api.ok('GET',f'/meetings/{mid}/records')
    assert any((r.get('payload') or {}).get('text')==material for r in rows(records))
    meeting.get_by_role('button',name='结束会议',exact=True).click()
    confirm=ui.page.get_by_role('dialog').last
    if confirm.is_visible():
        button=confirm.get_by_role('button',name=re.compile('结束会议|确\\s*定')).last
        if button.is_visible():button.click()
    wait_for(ui,lambda:ui.api.ok('GET',f'/meetings/{mid}').get('status')=='ended','Meeting did not end')
    ui.launch();ui.open(group)
    material_message=wait_for(ui,lambda:[m for m in rows(ui.api.messages(group['id'])) if '【会议纪要素材】' in str(m.get('content'))],'Meeting minutes trigger missing',45)[0]
    replies=ui.wait_reply(group,material_message,180)
    body='\n'.join(str(m.get('content')) for m in replies)
    assert all(token in body for token in (message_data.name,'50','43','7','林杉')),'[BUSINESS] Meeting minutes omitted supplied facts'
    message_data.note('meeting_minutes_verified',meeting_id=mid,records=records,replies=replies,ingested=ingested)


@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-032')
def test_project_member_sync_and_project_group_chat(message_clients,message_accounts,message_data):
    a,b=message_clients
    project=a.api.ok('POST','/projects',{'project_name':message_data.name,'project_desc':'自动化项目群联动','git_from':'manual'})
    pid=str(project['id']);message_data.projects.append(pid);message_data.persist();message_data.note('project_created',project=project)
    a.api.ok('POST',f'/projects/{pid}/members',{'member_type':'user','member_id':str(message_accounts[1]['account'].user_id),'role':'member'})
    members=rows(a.api.ok('GET',f'/projects/{pid}/members'))
    assert any(str(m['member_id'])==str(message_accounts[1]['account'].user_id) for m in members)
    convs=rows(a.api.ok('GET','/conversations'))
    matches=[c for c in convs if str(c.get('id'))==str(project['conversation_id']) and c.get('conversation_source')=='project_group' and str(c.get('source_id'))==pid]
    assert len(matches)==1,'[BUSINESS] Project must create one associated conversation'
    c=matches[0];assert c.get('space_id')
    a.open(c);b.open(c)
    text='项目群双端联动 '+message_data.name
    composer=a.win.get_by_role('textbox',name=re.compile(r'^在 .+ 频道发言，@ 成员$'))
    composer.fill(text)
    sent=response(a,'POST',f'/conversations/{c["id"]}/messages',
                  lambda:a.win.get_by_role('button',name='发布',exact=True).click())
    assert sent.get('content')==text and sent.get('message_id'),'[CONTRACT] Published channel post lost its content or ID'
    for client in (a,b):
        post=client.win.locator(f'article[data-post-id="{sent["message_id"]}"]')
        expect(post).to_contain_text(text,timeout=15000)
        assert client.api.one(c['id'],text,message_id=sent['message_id'])['content']==text
    expect(composer).to_have_value('')
    cmembers=rows(a.api.ok('GET',f'/conversations/{c["id"]}/members'))
    assert any(str(m['member_id'])==str(message_accounts[1]['account'].user_id) for m in cmembers)
    a.win.get_by_role('button',name='更多操作',exact=True).click()
    menu=a.page.get_by_role('menu')
    expect(menu).to_be_visible()
    expect(menu.get_by_role('menuitem',name='解散群聊',exact=True)).to_have_count(0)
    expect(menu.get_by_role('menuitem',name='退出群聊',exact=True)).to_have_count(0)
    a.page.keyboard.press('Escape')
    message_data.note('project_group_verified',project=project,conversation=c,members=members,conversation_members=cmembers)


@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-033')
def test_group_ai_reply_modes_leader_and_member_permissions(agent_chat,message_clients,message_accounts,message_data):
    ui,agent,_=agent_chat;b=message_clients[1]
    g=message_data.group(message_accounts[1]['account'],agents=[agent['id']]);ui.open(g);b.open(g)
    for mode,label in [('all','所有 AI 同事回复'),('mentions','仅被提及的 AI 同事'),('auto','自动（Leader 协调）')]:
        panel=ui.panel('群设置');open_setting(ui,panel,'回复模式')
        response(ui,'PUT',f'/conversations/{g["id"]}',lambda:ui.page.get_by_role('option',name=label,exact=True).click())
        assert ui.api.conversation(g['id'])['reply_mode']==mode
        ui.reload(g);assert ui.api.conversation(g['id'])['reply_mode']==mode
    panel=ui.panel('群设置');open_setting(ui,panel,'Leader')
    response(ui,'PUT',f'/conversations/{g["id"]}',lambda:ui.page.get_by_role('option',name=agent['agent_name'],exact=True).click())
    assert str(ui.api.conversation(g['id'])['leader_agent_id'])==str(agent['id'])
    ui.close_panel();m=ui.send(g,'请仅回答 6+8 的结果，不使用其他工具。')
    replies=ui.wait_reply(g,m,180)
    assert any(str(x.get('sender_id'))==str(agent['id']) and '14' in str(x.get('content')) for x in replies)
    response(ui,'PUT',f'/conversations/{g["id"]}',lambda:ui.panel('群设置').get_by_role('button',name='清除 Leader',exact=True).click())
    wait_for(ui,lambda:not ui.api.conversation(g['id']).get('leader_agent_id'),'Leader was not cleared')
    b.api.denied('PUT',f'/conversations/{g["id"]}',{'reply_mode':'all'})
    message_data.note('reply_settings_verified',conversation=ui.api.conversation(g['id']),replies=replies)


@pytest.mark.case('MESSAGE-039')
def test_automation_task_create_edit_disable_delete(message_clients,message_data):
    """Original task manager now lives in Message -> Automation."""
    from datetime import datetime, timedelta
    ui=message_clients[0];d=message_data
    agent=ui.api.ok('GET','/agents/super')
    name='自动化 '+d.name;description='只读取本测试空间；本轮仅验证计划管理，不立即执行。'
    ui.navigate('自动化')
    search=ui.win.get_by_role('textbox',name='搜索任务名称或 ID',exact=True)
    expect(search).to_be_visible(timeout=30000)
    def show_all_tasks():
        # Entering/reloading the board may select Completed, which hides pending tasks.
        status=ui.win.get_by_role('radiogroup',name='任务状态',exact=True)
        status.get_by_text('全部',exact=True).click()
        expect(status.get_by_role('radio',name='全部',exact=True)).to_be_checked()
        recurrence=ui.win.get_by_role('radiogroup',name='执行方式',exact=True)
        recurrence.get_by_text('全部',exact=True).click()
        expect(recurrence.get_by_role('radio',name='全部',exact=True)).to_be_checked()
    show_all_tasks()
    ui.win.get_by_role('button',name='新建任务',exact=True).click()
    form=ui.page.get_by_role('complementary').filter(has=ui.page.get_by_role('heading',name='新建任务',exact=True))
    expect(form).to_be_visible()
    form.get_by_role('textbox',name='任务名称',exact=True).fill(name)
    form.get_by_role('textbox',name='需求描述',exact=True).fill(description)
    def choose(container,label,value,searchable=True):
        field=container.get_by_role('combobox',name=label,exact=True)
        field.click()
        if searchable:field.fill(value)
        dropdown=ui.page.locator('.ant-select-dropdown:visible')
        dropdown.get_by_text(value,exact=True).click()
    choose(form,'输出空间',d.name)
    choose(form,re.compile(r'^执行 Agent(?:（可选）)?$'),agent['agent_name'])
    choose(form,'可读数据空间',d.name)
    form.get_by_role('textbox',name='任务名称',exact=True).click()
    form.get_by_text('每周',exact=True).click()
    # Choose two days ahead so the fixture cannot run while lifecycle checks execute.
    weekday=['周一','周二','周三','周四','周五','周六','周日'][(datetime.now()+timedelta(days=2)).weekday()]
    choose(form,'星期',weekday,searchable=False)
    created=response(ui,'POST','/tasks',lambda:form.get_by_role('button',name='创建任务',exact=True).click())
    task_id=str(created.get('id') or created.get('task_id'))
    assert task_id and task_id!='None','[BUSINESS] Create automation did not return a task ID'
    d.tasks.append(task_id);d.note('automation_created_from_message',task=created)
    task=ui.api.ok('GET',f'/tasks/{task_id}')
    assert task['task_name']==name and task.get('prompt')==description
    assert str(task.get('target_space_id'))==d.root and str(task.get('agent_id'))==str(agent['id'])
    assert d.root in [str(x) for x in task.get('data_space_ids',[])]
    assert task.get('schedule_expr'),'[BUSINESS] Weekly task lost its schedule'
    # Close the automatic detail drawer before searching the board.
    heading=ui.win.get_by_role('heading',name=name,exact=True)
    expect(heading).to_be_visible(timeout=20000)
    ui.page.get_by_role('complementary').filter(has=ui.page.get_by_role('heading',name=name,exact=True)).get_by_role('button',name=re.compile(r'^(关闭|返回列表)$')).click()
    search.fill(task_id)
    entry=ui.win.get_by_role('button').filter(has_text=name)
    expect(entry).to_have_count(1,timeout=20000);entry.click()
    expect(ui.win.get_by_role('heading',name=name,exact=True)).to_be_visible(timeout=20000)
    ui.win.get_by_role('button',name=re.compile(r'^编辑(?:任务)?$')).click()
    # The modal mounts asynchronously after clicking Edit; do not branch on count().
    edit=ui.page.get_by_role('dialog',name='编辑任务',exact=True).or_(
        ui.page.get_by_role('complementary').filter(has=ui.page.get_by_role('heading',name='编辑任务',exact=True)))
    expect(edit).to_be_visible(timeout=20000)
    renamed=name+' 已编辑'
    edit.get_by_role('textbox',name='任务名称',exact=True).fill(renamed)
    response(ui,'PUT',f'/tasks/{task_id}',lambda:edit.get_by_role('button',name=re.compile(r'^保\s*存(?:修改)?$')).click())
    assert ui.api.ok('GET',f'/tasks/{task_id}')['task_name']==renamed
    ui.win.get_by_role('button',name=re.compile(r'^(?:停\s*用|禁\s*用)(?:任务)?$')).click()
    confirm=ui.page.get_by_role('dialog').last
    response(ui,'POST',f'/tasks/{task_id}/disable',lambda:confirm.get_by_role('button',name=re.compile(r'^(?:停\s*用|禁\s*用)(?:任务)?$')).click())
    assert ui.api.ok('GET',f'/tasks/{task_id}')['entity_status']=='disabled'
    ui.page.reload(wait_until='commit');ui.launch();ui.navigate('自动化')
    heading=ui.win.get_by_role('heading',name=renamed,exact=True)
    drawer=ui.page.get_by_role('complementary').filter(has=ui.page.get_by_role('heading',name=renamed,exact=True))
    if drawer.is_visible():drawer.get_by_role('button',name=re.compile(r'^(关闭|返回列表)$')).click()
    show_all_tasks()
    ui.win.get_by_role('textbox',name='搜索任务名称或 ID',exact=True).fill(task_id)
    entry=ui.win.get_by_role('button').filter(has_text=renamed)
    expect(entry).to_have_count(1,timeout=20000);entry.click()
    expect(ui.win.get_by_role('heading',name=renamed,exact=True)).to_be_visible()
    expect(ui.win.get_by_role('button',name=re.compile(r'^启\s*用(?:任务)?$'))).to_be_visible()
    # Disabling the schedule preserves the already-created instance; cancel it before deletion.
    cancel=ui.win.get_by_role('button',name=re.compile(r'^取\s*消(?:本次执行)?$'))
    if cancel.is_visible():
        cancel.click()
        confirm=ui.page.get_by_role('dialog').last
        response(ui,'POST',f'/tasks/{task_id}/cancel',lambda:confirm.get_by_role('button',name=re.compile(r'^取\s*消(?:本次执行)?$')).click())
    delete=ui.win.get_by_role('button',name=re.compile(r'^删\s*除(?:任务)?$'))
    expect(delete).to_be_enabled(timeout=30000)
    delete.click()
    confirm=ui.page.get_by_role('dialog').last
    response(ui,'DELETE',f'/tasks/{task_id}',lambda:confirm.get_by_role('button',name=re.compile(r'^(删除任务|删\s*除)$')).click())
    deleted=ui.api.call('GET',f'/tasks/{task_id}')
    assert not deleted.ok and deleted.code in (40400,40401),'[BUSINESS] Deleted automation remains accessible'
    d.note('automation_lifecycle_verified',task_id=task_id,schedule=task['schedule_expr'],deleted=True)
