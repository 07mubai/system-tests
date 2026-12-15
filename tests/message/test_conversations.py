"""Independent group scenarios, each with persisted business assertions."""
import re, time, uuid
import pytest
from playwright.sync_api import expect
from support.message import rows
from support.message_extended import wait, create_agent
from support.auth_api import result, require_success

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

@pytest.mark.case('MESSAGE-001')
def test_window_close_reopen_and_minimize(pair):
    a,b,g=pair
    a.win.get_by_role('button',name='最小化',exact=True).first.click()
    a.launch();expect(a.editor).to_be_visible()
    a.win.get_by_role('button',name='关闭',exact=True).first.click()
    a.launch();a.open(g);a.send(g,'窗口恢复后实际发送 '+g['name'])
    expect(b.main.get_by_text('窗口恢复后实际发送 '+g['name'],exact=True)).to_be_visible(timeout=15000)

@pytest.mark.case('MESSAGE-006')
def test_conversation_name_search_filters_and_summary(pair):
    a,b,g=pair;text='列表摘要 '+g['name'];a.send(g,text)
    a.win.get_by_role('textbox',name='搜索会话',exact=True).fill('no-match-'+uuid.uuid4().hex)
    expect(a.win.get_by_role('complementary').get_by_role('button').filter(has_text=g['name'])).to_have_count(0)
    a.win.get_by_role('textbox',name='搜索会话',exact=True).fill('')
    # Search now groups results into regions; the old Group/All filter tabs are gone.
    a.win.get_by_role('textbox',name='搜索会话',exact=True).fill(g['name'])
    region=a.win.get_by_role('region',name='群聊',exact=True)
    expect(region.get_by_role('heading',name=re.compile(r'^群聊'))).to_be_visible()
    expect(region.locator(f'[data-conv-id="{g["id"]}"]')).to_contain_text(text)
    a.open(g)

@pytest.mark.case('MESSAGE-007')
def test_draft_survives_switch_and_reload(pair,message_data,message_accounts):
    a,b,g=pair;draft='草稿 '+g['name'];other=message_data.group(message_accounts[1]['account'],g['name']+'B')
    a.editor.press_sequentially(draft);expect(a.editor).to_contain_text(draft)
    a.open(other);expect(a.editor).to_have_text('')
    a.open(g);expect(a.editor).to_contain_text(draft)
    a.reload(g);expect(a.editor).to_contain_text(draft)
    assert not [m for m in rows(a.api.messages(g['id'])) if m.get('content')==draft]
    a.send(g,draft)

@pytest.mark.case('MESSAGE-008')
@pytest.mark.parametrize('switch_index,field',[(0,'muted_flag'),(1,'flagged_flag')],ids=['mute','pin'])
def test_mute_pin_ui_persistence_and_personal_scope(pair,switch_index,field,message_data):
    a,b,g=pair;panel=a.panel('群设置');control=panel.get_by_role('switch').nth(switch_index)
    control.click();expect(control).to_be_checked();a.reload(g)
    expect(a.panel('群设置').get_by_role('switch').nth(switch_index)).to_be_checked()
    expect(b.panel('群设置').get_by_role('switch').nth(switch_index)).not_to_be_checked()
    a.panel('群设置').get_by_role('switch').nth(switch_index).click()
    expect(a.panel('群设置').get_by_role('switch').nth(switch_index)).not_to_be_checked()
    message_data.note('preference_scope_verified',preference=field)

@pytest.mark.case('MESSAGE-009')
def test_read_receipt_for_actual_receiver(pair):
    a,b,g=pair;text='阅读回执 '+g['name'];m=a.send(g,text)
    expect(b.main.get_by_text(text,exact=True)).to_be_visible(timeout=15000)
    b.api.ok('POST',f'/conversations/{g["id"]}/read')
    expect(a.main.get_by_role('button',name=re.compile('已读 [1-9]'))).to_be_visible(timeout=15000)
    persisted=a.api.one(g['id'],text)
    assert int(persisted.get('read_count') or 0)>=1,'[BUSINESS] UI read receipt not backed by read_count'

@pytest.mark.case('MESSAGE-010')
def test_clear_history_is_personal_and_new_messages_arrive(pair):
    a,b,g=pair;text='清空之前 '+g['name'];a.send(g,text)
    a.panel('群设置').get_by_role('button',name='清空聊天记录',exact=True).click()
    a.confirm();a.close_panel();a.reload(g)
    expect(a.main.get_by_text(text,exact=True)).to_have_count(0)
    assert b.api.one(g['id'],text)
    expect(b.main.get_by_text(text,exact=True)).to_be_visible()
    b.send(g,'清空以后 '+g['name']);expect(a.main.get_by_text('清空以后 '+g['name'],exact=True)).to_be_visible(timeout=15000)

@pytest.mark.case('MESSAGE-011')
@pytest.mark.parametrize('text',['中文 English 😀','第一行\n第二行'],ids=['unicode','multiline'])
def test_text_send_unicode_and_shift_enter(pair,text):
    a,b,g=pair;text+=' '+g['name']
    if '\n' in text:
        first,second=text.split('\n');a.editor.fill(first);a.editor.press('Shift+Enter');a.editor.press_sequentially(second)
        expect(a.editor).to_contain_text(first);expect(a.editor).to_contain_text(second);a.editor.press('Enter')
        expect(b.main.get_by_text(re.compile(re.escape(first)+r'\s*'+re.escape(second)))).to_be_visible(timeout=15000)
        a.api.one(g['id'],text)
    else:a.send(g,text);expect(b.main.get_by_text(text,exact=True)).to_be_visible(timeout=15000)

@pytest.mark.case('MESSAGE-012')
def test_literal_html_does_not_execute(pair):
    a,b,g=pair
    text='<img src=x onerror="window.__qaMessageExecuted=1"> **测试** `code` '+g['name']
    a.editor.fill(text);a.editor.press('Enter')
    expect(b.main).to_contain_text(text,timeout=15000)
    stored=next(m for m in rows(a.api.messages(g['id'])) if g['name'] in (m.get('content') or '') and m.get('sender_type')=='user')
    assert '&lt;img' in stored['content'] or '<img' in stored['content']
    assert not b.main.locator('img[onerror]').count()
    assert a.page.evaluate('window.__qaMessageExecuted') is None
    assert b.page.evaluate('window.__qaMessageExecuted') is None

@pytest.mark.case('MESSAGE-013')
def test_realtime_send_edit_recall_without_reload(pair):
    a,b,g=pair;text='实时 '+g['name'];m=a.send(g,text)
    expect(b.main.get_by_text(text,exact=True)).to_be_visible(timeout=15000)
    a.api.ok('PUT',f'/messages/{m["message_id"]}',{'content':text+'修改','mention_user_ids':[]})
    expect(b.main.get_by_text(text+'修改',exact=True)).to_be_visible(timeout=15000)
    a.api.ok('DELETE',f'/messages/{m["message_id"]}')
    expect(b.main.get_by_text(text+'修改',exact=True)).to_have_count(0,timeout=15000)

@pytest.mark.case('MESSAGE-014')
@pytest.mark.fault_injection
def test_offline_send_then_restore_no_duplicate(pair,message_data):
    a,b,g=pair;text='离线恢复 '+g['name'];a.page.context.set_offline(True)
    try:
        a.editor.fill(text);a.editor.press('Enter')
        assert not [m for m in rows(b.api.messages(g['id'])) if m.get('content')==text]
    finally:a.page.context.set_offline(False)
    expect(b.main.get_by_text(text,exact=True)).to_be_visible(timeout=45000)
    a.api.one(g['id'],text);message_data.note('offline_recovered_exactly_once')

@pytest.mark.case('MESSAGE-016')
def test_reply_links_exact_original_message(pair):
    a,b,g=pair;text='被回复 '+g['name'];m=a.send(g,text)
    a.menu(text,'回复');a.send(g,'回复内容 '+g['name'])
    reply=a.api.one(g['id'],'回复内容 '+g['name'])
    assert str(reply['reply_to_message_id'])==str(m['message_id'])
    expect(b.main.get_by_text('回复内容 '+g['name'],exact=True)).to_be_visible(timeout=15000)

@pytest.mark.case('MESSAGE-017')
def test_edit_cancel_save_and_persist(pair):
    a,b,g=pair;text='编辑原文 '+g['name'];m=a.send(g,text)
    expect(b.main.get_by_text(text,exact=True)).to_be_visible(timeout=15000)
    a.data.note('edit_receiver_original_visible',conversation_id=str(g['id']),message_id=str(m['message_id']))
    a.menu(text,'编辑');a.main.get_by_role('textbox').first.fill('取消的编辑')
    a.main.get_by_role('button',name=re.compile('取\\s*消')).click();assert a.api.one(g['id'],text)
    a.menu(text,'编辑');a.main.get_by_role('textbox').first.fill(text+'已保存')
    saved_text=text+'已保存'
    started=time.monotonic()
    with a.page.expect_response(lambda r:r.url.endswith('/messages/'+str(m['message_id'])) and r.request.method=='PUT') as pending:
        a.main.get_by_role('button',name=re.compile('保\\s*存')).click()
    response=pending.value
    a.data.note('edit_save_response',message_id=str(m['message_id']),http_status=response.status,
                response_elapsed_ms=round((time.monotonic()-started)*1000))
    try:
        expect(a.main.get_by_text(saved_text,exact=True)).to_be_visible(timeout=15000)
        a.data.note('edit_sender_body_updated',elapsed_ms=round((time.monotonic()-started)*1000))
        expect(b.main.get_by_text(saved_text,exact=True)).to_be_visible(timeout=15000)
        a.data.note('edit_receiver_body_updated',elapsed_ms=round((time.monotonic()-started)*1000))
    except AssertionError:
        a.data.note('edit_body_update_timeout',elapsed_ms=round((time.monotonic()-started)*1000),
                    persisted_message=a.api.one(g['id'],saved_text))
        raise
    a.reload(g);expect(a.main.get_by_text(text+'已保存',exact=True)).to_be_visible()
    assert a.api.one(g['id'],text+'已保存')['edited_flag']==1

@pytest.mark.case('MESSAGE-018')
def test_recall_self_and_forbid_other_user(pair):
    a,b,g=pair;text='撤回权限 '+g['name'];m=a.send(g,text)
    expect(b.main.get_by_text(text,exact=True)).to_be_visible(timeout=15000)
    b.api.denied('DELETE',f'/messages/{m["message_id"]}')
    assert a.api.one(g['id'],text)
    a.menu(text,'撤回');a.confirm()
    expect(b.main.get_by_text(text,exact=True)).to_have_count(0,timeout=15000)
    assert not a.api.search(g['id'],text),'[BUSINESS] Recalled text still appears in search'

@pytest.mark.case('MESSAGE-021')
def test_history_cursor_and_literal_keyword_search(pair):
    a,b,g=pair;text='分页 '+g['name'];sent=[]
    for i in range(27):sent.append(a.api.send(g['id'],f'{text} {i:02}')['message_id'])
    first=a.api.messages(g['id'],20)
    assert first.get('has_more') and first.get('next_cursor'),'[BUSINESS] Pagination missing continuation cursor'
    second=a.api.ok('GET',f'/conversations/{g["id"]}/messages?limit=20&direction=older&cursor={first["next_cursor"]}&mark_read=false')
    ids=[str(m['message_id']) for m in rows(first)+rows(second)]
    assert len(ids)==len(set(ids)),'[BUSINESS] Duplicate messages between cursor pages'
    assert set(map(str,sent))<=set(ids),'[BUSINESS] Missing seeded messages across pages'
    assert len(a.api.search(g['id'],text))==27
    literal='边界 %_ '+g['name'];a.api.send(g['id'],literal)
    assert len(a.api.search(g['id'],literal))==1,'[BUSINESS] Literal percent/underscore search did not match only its source'
    assert not a.api.search(g['id'],'no-match-'+uuid.uuid4().hex)
    a.main.get_by_role('button',name='搜索聊天记录',exact=True).click()
    a.win.get_by_role('dialog').get_by_role('textbox').fill(text)
    # Persisted search contract above; UI panel must display actual matching message.
    expect(a.win.get_by_text(text+' 00',exact=True).last).to_be_visible(timeout=15000)

@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-025')
def test_create_group_ui_members_and_space(message_clients,message_accounts,message_data):
    a,b=message_clients;a.win.get_by_role('button',name='创建',exact=True).click()
    a.page.get_by_text('创建群组',exact=True).click();d=a.page.get_by_role('dialog',name='创建群组',exact=True)
    d.get_by_role('textbox',name='群名字',exact=True).fill(message_data.name)
    search=d.get_by_role('combobox',name='搜索姓名',exact=True);search.fill(message_accounts[1]['name'])
    d.get_by_role('option').filter(has_text=message_accounts[1]['name']).click()
    from support.auth_api import result,require_success
    with a.page.expect_response(lambda r:r.url.endswith('/api/v1/conversations') and r.request.method=='POST') as pending:
        d.get_by_role('button',name='创 建',exact=True).click()
    g=require_success(result(pending.value),'UI create group')
    cid=str(g['id']);message_data.conversations.append(cid);message_data.conversation_spaces[cid]=str(g['space_id']);message_data.spaces.append(str(g['space_id']));message_data.persist()
    members=a.api.ok('GET',f'/conversations/{cid}/members')
    assert {str(m['member_id']) for m in members}=={x['account'].user_id for x in message_accounts}
    assert a.api.ok('GET',f'/spaces/{g["space_id"]}')
    b.open(g);a.open(g);a.send(g,'建群后发送 '+message_data.name)
    expect(b.main.get_by_text('建群后发送 '+message_data.name,exact=True)).to_be_visible(timeout=15000)

@pytest.mark.case('MESSAGE-026')
def test_group_name_announcement_and_panel(pair):
    a,b,g=pair;panel=a.panel('群公告')
    a.api.ok('PUT',f'/conversations/{g["id"]}',{'name':g['name']+'R','announcement':'群公告 '+g['name']})
    expect(b.main.get_by_role('button',name='打开会话面板',exact=True).first).to_contain_text(g['name']+'R',timeout=15000)
    g['name']+='R';a.reload(g)
    panel=a.panel('群公告');expect(panel).to_contain_text('群公告')
    for section in ('成员','定时任务','群设置'):
        a.panel(section)
        expected={'成员':'成员 ·','定时任务':'定时任务','群设置':'回复模式'}[section]
        expect(panel).to_contain_text(expected)
    conv=a.api.conversation(g['id'])
    assert conv['announcement'].startswith('群公告 ')

@pytest.mark.case('MESSAGE-027')
def test_invite_mode_member_permission_contract(pair,message_accounts):
    a,b,g=pair;uid=message_accounts[0]['account'].user_id
    # Duplicate owner is harmless, but must still pass permission check before duplicate handling.
    b.api.denied('POST',f'/conversations/{g["id"]}/members',[{'member_type':'user','member_id':uid}])
    a.panel('群设置').get_by_role('switch').nth(2).click()
    expect(a.panel('群设置').get_by_role('switch').nth(2)).to_be_checked()
    assert a.api.conversation(g['id'])['invite_mode']=='member'
    b.api.ok('POST',f'/conversations/{g["id"]}/members',[{'member_type':'user','member_id':uid}])

@pytest.mark.case('MESSAGE-028')
def test_member_leave_rejoin_history_and_owner_cannot_leave(pair,message_accounts):
    a,b,g=pair;text='重入历史 '+g['name'];a.send(g,text)
    a.api.denied('POST',f'/conversations/{g["id"]}/leave',{})
    b.api.ok('POST',f'/conversations/{g["id"]}/leave',{})
    b.api.denied('GET',f'/conversations/{g["id"]}/messages?limit=10')
    a.api.ok('POST',f'/conversations/{g["id"]}/members',[{'member_type':'user','member_id':message_accounts[1]['account'].user_id}])
    assert b.api.one(g['id'],text)
    b.reload(g);expect(b.main.get_by_text(text,exact=True)).to_be_visible()

@pytest.mark.case('MESSAGE-029')
def test_owner_admin_member_permissions_contract(pair,message_accounts):
    a,b,g=pair;uid=message_accounts[1]['account'].user_id;owner=message_accounts[0]['account'].user_id
    b.api.denied('PUT',f'/conversations/{g["id"]}',{'name':g['name']+'illegal'})
    a.api.ok('POST',f'/conversations/{g["id"]}/members/user/{uid}/admin',{'admin_flag':True})
    members=b.api.ok('GET',f'/conversations/{g["id"]}/members')
    assert next(m for m in members if str(m['member_id'])==uid)['admin_flag']==1
    b.api.denied('POST',f'/conversations/{g["id"]}/members/user/{owner}/admin',{'admin_flag':True})
    b.api.denied('DELETE',f'/conversations/{g["id"]}/members/user/{owner}')
    b.api.denied('POST',f'/conversations/{g["id"]}/disband',{})
    a.api.ok('POST',f'/conversations/{g["id"]}/members/user/{uid}/admin',{'admin_flag':False})
    b.reload(g);expect(b.editor).to_be_visible()

@pytest.mark.case('MESSAGE-030')
def test_transfer_owner_ui_and_restore(pair,message_accounts,message_data):
    a,b,g=pair
    old=str(message_accounts[0]['account'].user_id);new=str(message_accounts[1]['account'].user_id)
    path=f'/conversations/{g["id"]}'
    def members():return rows(a.api.ok('GET',path+'/members'))
    def role(uid):return next((m.get('member_role') for m in members() if str(m['member_id'])==uid),None)
    agent=create_agent(a.api,message_data,30);aid=str(agent['id'])
    if a.api.conversation(g['id']).get('invite_mode')!='owner_admin':
        a.panel('群设置').get_by_role('switch').nth(2).click()
        a.close_panel()
    wait(a,lambda:a.api.conversation(g['id'])['invite_mode']=='owner_admin','Owner/admin invitation mode was not persisted')
    try:
        a.panel('群设置').get_by_role('button',name='转让群主',exact=True).click()
        d=a.page.get_by_role('dialog',name='转让群主',exact=True)
        d.get_by_role('button').filter(has_text=message_accounts[1]['name']).click()
        with a.page.expect_response(lambda r:r.url.endswith(path+'/transfer') and r.request.method=='POST') as pending:
            a.page.get_by_role('tooltip').get_by_role('button',name=re.compile(r'^确\s*定$')).click()
        response=require_success(result(pending.value),'UI transfer ownership')
        message_data.note('owner_transfer_response',response=response)
        wait(a,lambda:role(new)=='owner' and role(old)!='owner','Confirmed transfer did not update owner')
        b.reload(g)
        expect(b.panel('群设置').get_by_role('button',name='转让群主',exact=True)).to_be_visible()
        b.close_panel()
        a.api.denied('POST',path+'/members',[{'member_type':'agent','member_id':aid}])
        b.api.ok('POST',path+'/members',[{'member_type':'agent','member_id':aid}])
        wait(b,lambda:any(str(m['member_id'])==aid and m['member_type']=='agent' for m in members()),'New owner could not add member')
        a.api.denied('DELETE',path+'/members/agent/'+aid)
        b.api.ok('DELETE',path+'/members/agent/'+aid)
        wait(b,lambda:not any(str(m['member_id'])==aid and m['member_type']=='agent' for m in members()),'New owner could not remove member')
        b.api.ok('POST',path+'/members/user/'+old+'/admin',{'admin_flag':True})
        wait(b,lambda:any(str(m['member_id'])==old and m.get('admin_flag')==1 for m in members()),'New owner could not appoint admin')
        b.api.ok('POST',path+'/members/user/'+old+'/admin',{'admin_flag':False})
        wait(b,lambda:any(str(m['member_id'])==old and m.get('admin_flag')==0 for m in members()),'New owner could not revoke admin')
        message_data.note('new_owner_permissions_verified',new_owner=new,added_removed_agent=aid,old_owner_denied=True,admin_grant_revoke=True)
    finally:
        if role(new)=='owner':
            b.api.ok('POST',path+'/transfer',{'member_type':'user','member_id':old})
            wait(a,lambda:role(old)=='owner','Failed to restore original owner')
            message_data.note('original_owner_restored')

@pytest.mark.case('MESSAGE-031')
def test_disband_denies_history_and_recycles_space(pair,message_data):
    a,b,g=pair;a.send(g,'解散历史 '+g['name']);a.panel('群设置').get_by_role('button',name='解散群聊',exact=True).click()
    # The confirmation click starts an asynchronous mutation. Check permissions
    # only after the server confirms disbanding, and record the actual response.
    path=f'/conversations/{g["id"]}/disband'
    with a.page.expect_response(lambda r:r.request.method=='POST' and r.url.split('?')[0].endswith(path)) as pending:
        a.page.get_by_role('tooltip').filter(has_text='确定解散').get_by_role('button',name=re.compile(r'^确\s*定$')).click()
    response=result(pending.value)
    message_data.note('group_disband_response',conversation_id=str(g['id']),http_status=response.status,business_code=response.code)
    require_success(response,'UI disband group')
    message_data.disbanded.append(str(g['id']));message_data.persist()
    denied=b.api.denied('GET',f'/conversations/{g["id"]}/messages?limit=20')
    message_data.note('disbanded_history_denied',conversation_id=str(g['id']),http_status=denied.status,business_code=denied.code)
    assert not any(str(c['id'])==str(g['id']) for c in rows(b.api.ok('GET','/conversations?page_size=100')))
    trash=rows(a.api.ok('GET','/trash?page=1&page_size=100'))
    assert any(str(x.get('item_id') or x.get('id'))==str(g['space_id']) for x in trash),'[BUSINESS] Disbanded group space absent from trash'

@pytest.mark.case('MESSAGE-046')
def test_settings_usage_periods_and_shortcuts(pair,message_data):
    a,b,g=pair;a.win.get_by_role('button',name='设置',exact=True).click()
    expect(a.page.get_by_role('tab',name='通用',exact=True)).to_be_visible()
    # Usage statistics remain an API assertion; the current Settings UI has no Usage tab.
    message_data.note('settings_usage_scope',ui_entry='removed',ranges=['24h','7d'])
    for period in ('24h','7d'):
        d=a.api.ok('GET',f'/llm-configs/usage/stats?range={period}')
        message_data.note('usage_statistics',period=period,response=d)
    a.page.get_by_role('tab',name='快捷键',exact=True).click()
    expect(a.page.get_by_role('dialog')).to_contain_text('Ctrl')

@pytest.mark.case('MESSAGE-048')
def test_nonmember_and_invalid_input_contracts(pair,message_accounts):
    a,b,g=pair;api=a.api
    b.api.ok('POST',f'/conversations/{g["id"]}/leave',{})
    before=len(rows(api.messages(g['id'])))
    b.api.denied('GET',f'/conversations/{g["id"]}/messages?limit=100')
    b.api.denied('POST',f'/conversations/{g["id"]}/messages',{'content':'unauthorized','message_type':'text'})
    assert len(rows(api.messages(g['id'])))==before
    for method,path,body in [('POST',f'/conversations/{g["id"]}/members',{}),('POST',f'/conversations/{g["id"]}/messages',{'content':'bad mention','mention_user_ids':['invalid']}),('GET',f'/conversations/{g["id"]}/messages/search?limit=20',None)]:
        r=api.call(method,path,body);assert r.code in (40000,42200),f'[BUSINESS] Invalid input must be rejected; code={r.code}'
    unauth=api.rt.api.call('GET',f'/conversations/{g["id"]}/messages?limit=20')
    assert unauth.code in (40100,40101)
