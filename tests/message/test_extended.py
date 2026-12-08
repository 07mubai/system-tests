"""Additional release coverage. Missing prerequisites are explicit blockers, never passes."""
import json,re,time,uuid
import pytest
from playwright.sync_api import expect
from support.message import rows
from support.message_extended import wait,open_client,event_matches,own_single,create_agent
from tests.message.test_contacts import contacts,profile,targets
from support.auth_api import result,require_success

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

@pytest.mark.case('MESSAGE-002')
@pytest.mark.parametrize('role',['guest','admin'])
def test_directory_role_visibility(browser,message_role_accounts,message_accounts,message_data,role,settings):
    entry=message_role_accounts(role)
    ctx,ui,_=open_client(browser,entry,message_data)
    try:
        response=ui.api.call('GET','/org-directory')
        if role=='guest':
            assert response.code in (40300,40101) or (response.ok and not rows(response.data)),'[BUSINESS] Guest can see enterprise directory'
            ui.navigate('通讯录')
            # Current directory keeps the category visible even without organization access.
            organization=ui.win.get_by_role('navigation',name='通讯录',exact=True).get_by_role('button',name='企业成员',exact=True)
            expect(organization).to_be_visible()
            organization.click()
            assert organization.get_attribute('aria-expanded') is None,'[BUSINESS] Guest has expandable organization departments'
            ordinary=rows(message_accounts[0]['api'].ok('GET','/org-directory'))
            for department in ordinary:
                label=department.get('department_name')
                if label:expect(ui.win.get_by_role('button',name=label,exact=True)).to_have_count(0)
            for account in message_accounts:
                expect(ui.win.get_by_text(account['name'],exact=True)).to_have_count(0)
            ui.win.screenshot(path=str(message_data.artifact_dir/'guest-directory.png'))
            (message_data.artifact_dir/'guest-directory.txt').write_text(settings.redactor.clean(ui.win.aria_snapshot()),encoding='utf-8')
            message_data.note('guest_directory_isolation',api_code=response.code,departments_visible=0,category_retained=True)
        else:
            assert response.ok,'[BUSINESS] Superadmin cannot load directory'
            ordinary=message_accounts[0]['api'].ok('GET','/org-directory')
            visible=rows(response.data);limited=rows(ordinary)
            all_ids={str(d['department_id']) for d in visible};own_ids={str(d['department_id']) for d in limited}
            assert own_ids and own_ids<=all_ids,'[BUSINESS] Superadmin scope omits ordinary member departments'
            if settings.enterprise_scope=='multiple':
                assert own_ids<all_ids,'[BUSINESS] Superadmin scope does not include additional organizations'
            contacts(ui,'企业成员')
            roots=[d for d in visible if not d.get('parent_id')]
            assert roots,'[BUSINESS] Superadmin directory has no enterprise root'
            if settings.enterprise_scope=='multiple':
                assert len(roots)>=2,'[PRECONDITION] Need at least two enterprises'
            for root in roots:expect(ui.win.get_by_role('button').filter(has_text=root['department_name']).first).to_be_visible()
            message_data.note('directory_roles',admin_department_ids=sorted(all_ids),ordinary_department_ids=sorted(own_ids))
    finally:ctx.close()

@pytest.mark.case('MESSAGE-003')
@pytest.mark.parametrize('role',['guest',pytest.param('cross',marks=pytest.mark.cross_enterprise)])
def test_cross_scope_friend_request_and_single_access(browser,message_role_accounts,message_clients,message_accounts,message_data,role):
    entry=message_role_accounts(role,allow_existing=True);a=message_clients[0];target=str(entry['account'].user_id);owner=str(message_accounts[0]['account'].user_id)
    if role=='cross':
        directory=a.api.ok('GET','/org-directory')
        visible={str(m['user_id']) for d in rows(directory) for m in d.get('members',[])}
        assert target not in visible,'[PRECONDITION] Selected account is not outside ordinary organization scope'
    def verify_friends_ui():
        ctx,peer,_=open_client(browser,entry,message_data)
        try:
            for viewer,other,other_id,label in ((a,entry,target,'ordinary'),(peer,message_accounts[0],owner,role)):
                contacts(viewer,'我的朋友')
                expect(viewer.win.get_by_text(other['name'],exact=True).first).to_be_visible(timeout=15000)
                wait(viewer,lambda:targets(viewer.api.ok('GET','/contacts/friends'),other_id),'Friend missing from persisted list')
                viewer.win.screenshot(path=str(message_data.artifact_dir/(label+'-my-friends.png')))
                message_data.note('friend_visible_in_my_friends',viewer=label,friend_id=other_id)
        finally:ctx.close()
    if targets(a.api.ok('GET','/contacts/friends'),target):
        verify_friends_ui()
        message_data.note('existing_friendship_preserved',role=role,coverage='Both My friends UI entries verified; nonfriend/request branches not repeated on baseline')
        return
    if any(x.get('status')=='pending' for x in targets(a.api.ok('GET','/contacts/friend-requests/sent'),target)):
        pytest.skip('[BLOCKED] Preexisting friend request must be preserved')
    denied=a.api.denied('POST','/conversations',{'conversation_type':'single','member_type':'user','member_id':target})
    assert denied.code==40300,'[BUSINESS] Cross-scope nonfriend should be forbidden'
    requested=a.api.ok('POST','/contacts/friend-requests',{'target_type':'user','target_id':target})
    rid=str(requested.get('relation_id') or requested.get('id'));message_data.relationships.append({'delete_path':'/contacts/friend-requests/'+rid});message_data.persist()
    assert any(str(x.get('relation_id') or x.get('id'))==rid for x in rows(entry['api'].ok('GET','/contacts/friend-requests')))
    entry['api'].ok('POST',f'/contacts/friend-requests/{rid}/accept')
    message_data.relationships.append({'delete_path':'/contacts/friends/user/'+target});message_data.persist()
    verify_friends_ui()
    conv,created=own_single(a,message_data,target)
    if not created:pytest.skip('[BLOCKED] Existing cross-scope single preserved; friendship verified, send branch blocked')
    a.reload(conv);text='跨组织好友 '+message_data.name;a.send(conv,text)
    ctx,b,_=open_client(browser,entry,message_data)
    try:
        b.open(entry['api'].conversation(conv['id']));expect(b.main.get_by_text(text,exact=True)).to_be_visible(timeout=15000)
    finally:ctx.close()
    a.api.ok('DELETE','/contacts/friends/user/'+target)
    message_data.relationships.clear();message_data.persist()

@pytest.mark.case('MESSAGE-004')
def test_application_share_card_persist_receive_and_open(pair,message_data):
    a,b,g=pair
    apps=rows(a.api.ok('GET','/apps?page=1&page_size=100'))
    app=next((x for x in apps if x.get('app_key')=='sticky-notes' and x.get('entity_status')=='active'),None)
    if not app:pytest.skip('[BLOCKED] Sticky notes missing from shareable app catalog')
    share=a.api.ok('POST',f'/conversations/{g["id"]}/share',{'target_type':'app','target_id':str(app['id'])})
    message_data.note('app_share',app_id=app['id'],share=share)
    for ui in (a,b):expect(ui.main.get_by_text(app['app_name'],exact=True).last).to_be_visible(timeout=15000)
    a.reload(g);expect(a.main.get_by_text(app['app_name'],exact=True).last).to_be_visible()
    b.main.locator('[data-message-id]').filter(has=b.page.get_by_text(app['app_name'],exact=True)).last.get_by_role('button',name=re.compile(r'^打开(?:应用)?$')).click()
    expect(b.page.locator('.ds-window[data-app-id="sticky-notes"]').last).to_be_visible(timeout=20000)
    assert any('app' in str(m.get('message_type')) or str(app['id']) in json.dumps(m,ensure_ascii=False) for m in rows(a.api.messages(g['id']))),'[BUSINESS] Shared application card missing from persisted messages'

@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-005')
def test_user_profile_opens_and_reuses_single(message_clients,message_accounts,message_data):
    ui=message_clients[0];uid=message_accounts[1]['account'].user_id
    conv,created=own_single(ui,message_data,uid)
    tip=profile(ui,message_accounts[1]['name']);tip.get_by_role('button',name='发消息',exact=True).click()
    expect(ui.editor).to_be_visible()
    expect(ui.win.locator(f'[data-conv-id="{conv["id"]}"]')).to_have_class(re.compile(r'bg-msg-conv-active-bg'))
    again=ui.api.ok('POST','/conversations',{'conversation_type':'single','member_type':'user','member_id':str(uid)})
    assert str(conv['id'])==str(again['id']),'[BUSINESS] Profile single created duplicate conversation'
    if created:
        text='资料卡单聊 '+message_data.name;ui.send(conv,text)
        # A human single can have a generated name different from owner-facing one.
        message_data.note('profile_single',conversation_id=conv['id'],message=ui.api.one(conv['id'],text))
    else:message_data.note('profile_existing_single_opened_readonly',conversation_id=conv['id'])

@pytest.mark.case('MESSAGE-009')
def test_same_account_other_device_read_event(browser,pair,message_accounts,message_data):
    a,b,g=pair;away=message_data.group(message_accounts[1]['account'],g['name']+'away');a.open(away)
    ctx,other,events=open_client(browser,message_accounts[0],message_data)
    watcher_ctx,watcher,received=open_client(browser,message_accounts[0],message_data)
    try:
        other.open(away);watcher.open(away)
        text='多端阅读 '+g['name'];m=b.send(g,text)
        wait(a,lambda:int(a.api.conversation(g['id']).get('unread_count') or 0)>0,'Unread not incremented')
        # Capture unread badge on a device that remains on another conversation.
        search=watcher.win.get_by_role('textbox',name='搜索会话',exact=True);search.fill(g['name'])
        row=watcher.win.locator(f'[data-conv-id="{g["id"]}"]')
        badge=row.locator('.ant-badge-count')
        expect(badge).to_have_attribute('title','1',timeout=15000)
        other.open(g);expect(other.main.get_by_text(text,exact=True)).to_be_visible(timeout=15000)
        wait(watcher,lambda:event_matches(received,'read_receipt.updated',g['id'],reader_id=message_accounts[0]['account'].user_id),'Other device did not receive own read event')
        wait(watcher,lambda:int(watcher.api.conversation(g['id']).get('unread_count') or 0)==0,'Server unread did not clear')
        expect(badge).to_have_count(0,timeout=15000)
        message_data.note('multi_device_read',message_id=m['message_id'],events=received)
    finally:ctx.close();watcher_ctx.close()

@pytest.mark.case('MESSAGE-013')
def test_role_realtime_grant_and_revoke(browser,pair,message_accounts,message_data):
    a,b,g=pair;uid=message_accounts[1]['account'].user_id
    ctx,peer,events=open_client(browser,message_accounts[1],message_data)
    try:
        peer.open(g)
        for value in (True,False):
            start=len(events)
            a.api.ok('POST',f'/conversations/{g["id"]}/members/user/{uid}/admin',{'admin_flag':value})
            wait(peer,lambda:event_matches(events[start:],'conversation.member_changed',g['id'],member_id=uid,change_type='role_changed'),'Role change event missing')
            members=peer.api.ok('GET',f'/conversations/{g["id"]}/members')
            member=next(x for x in rows(members) if str(x['member_id'])==str(uid))
            assert bool(member.get('admin_flag'))==value
            # Permission changes must take effect immediately, without browser refresh.
            body={'name':g['name']+('R' if value else 'N')}
            if value:peer.api.ok('PUT',f'/conversations/{g["id"]}',body)
            else:peer.api.denied('PUT',f'/conversations/{g["id"]}',body)
        message_data.note('realtime_roles',events=events)
    finally:ctx.close()

@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-015')
def test_ai_mention_candidate_and_exact_persistence(message_clients,message_accounts,message_data):
    a,b=message_clients;agent=create_agent(a.api,message_data)
    g=message_data.group(message_accounts[1]['account'],agents=[agent['id']]);a.open(g)
    a.api.ok('PUT',f'/conversations/{g["id"]}',{'reply_mode':'mentions'})
    a.editor.fill('@');a.editor.press_sequentially(agent['agent_name'])
    candidate=a.page.get_by_role('tooltip').get_by_role('button').filter(has_text=agent['agent_name'])
    expect(candidate).to_have_count(1);candidate.click();a.editor.press_sequentially(' 请仅回答 2+3 的结果');a.editor.press('Enter')
    persisted=wait(a,lambda:[m for m in rows(a.api.messages(g['id'])) if m.get('sender_type')=='user' and '2+3' in (m.get('content') or '')],'AI mention not persisted')[0]
    mentions=persisted.get('mention_user_ids') or [];mentions=json.loads(mentions) if isinstance(mentions,str) else mentions
    assert any(x.get('type')=='agent' and str(x.get('id'))==str(agent['id']) for x in mentions)
    replies=a.wait_reply(g,persisted,180)
    assert any(str(m.get('sender_id'))==str(agent['id']) and '5' in str(m.get('content')) for m in replies)
    message_data.note('ai_mention',message=persisted,replies=replies)

@pytest.mark.case('MESSAGE-015')
def test_mention_all_filtered_empty_boundary(pair,message_data):
    a,b,g=pair;token='@no-match-'+uuid.uuid4().hex;a.editor.fill('@')
    expect(a.page.get_by_role('tooltip').get_by_role('button').first).to_be_visible()
    a.editor.press_sequentially(token[1:])
    # The candidate picker closes when filtering leaves zero matches.
    expect(a.page.get_by_role('tooltip')).to_have_count(0)
    a.editor.press('Enter')
    msg=wait(a,lambda:[m for m in rows(a.api.messages(g['id'])) if m.get('content')==token],'Literal unmatched mention missing')[0]
    mentions=msg.get('mention_user_ids') or [];mentions=json.loads(mentions) if isinstance(mentions,str) else mentions
    assert not mentions,'[BUSINESS] Empty candidate query created a mention'
    expect(b.main.get_by_text(token,exact=True)).to_be_visible(timeout=15000)

@pytest.mark.case('MESSAGE-016')
def test_multilevel_reply_keeps_immediate_parent_after_reload(pair,message_data):
    a,b,g=pair;previous=a.send(g,'根消息 '+g['name'])
    for level in range(1,4):
        a.menu(previous['content'],'回复');current=a.send(g,f'{level}级回复 '+g['name'])
        assert str(current['reply_to_message_id'])==str(previous['message_id']),'[BUSINESS] Nested reply lost immediate parent'
        expect(b.main.get_by_text(current['content'],exact=True)).to_be_visible(timeout=15000)
        previous=current
    a.reload(g)
    for level in range(1,4):
        msg=a.api.one(g['id'],f'{level}级回复 '+g['name'])
        parent_text=('根消息 ' if level==1 else f'{level-1}级回复 ')+g['name']
        assert str(msg['reply_to_message_id'])==str(a.api.one(g['id'],parent_text)['message_id'])
        expect(a.main.get_by_text(msg['content'],exact=True).last).to_be_visible()

@pytest.mark.case('MESSAGE-021')
def test_large_history_real_scroll_and_cursor_integrity(pair,message_data):
    a,b,g=pair;sent=[];prefix='长历史 '+g['name']
    count=250
    for i in range(count):
        sent.append(str(a.api.send(g['id'],f'{prefix} {i:03}')['message_id']))
        # Pace real writes below the default global IP bucket; no POST retry.
        a.page.wait_for_timeout(1100)
    all_ids=[];cursor=None
    while True:
        path=f'/conversations/{g["id"]}/messages?limit=30&direction=older&mark_read=false'+('&cursor='+cursor if cursor else '')
        batch=a.api.ok('GET',path);all_ids.extend(str(m['message_id']) for m in rows(batch))
        if not batch.get('has_more'):break
        new=batch.get('next_cursor');assert new and new!=cursor,'[BUSINESS] Pagination did not progress';cursor=new
        assert len(all_ids)<=300,'[BUSINESS] Pagination loop or duplicate pages'
    assert len(all_ids)==len(set(all_ids)) and set(sent)<=set(all_ids),'[BUSINESS] Large history loses/duplicates messages'
    requests=[]
    a.page.on('response',lambda r:requests.append(r.url) if f'/conversations/{g["id"]}/messages?' in r.url and 'cursor=' in r.url else None)
    a.reload(g);expect(a.main.get_by_text(f'{prefix} {count-1:03}',exact=True)).to_be_visible(timeout=20000)
    def scroll(top):
        a.main.locator('[data-message-id]').first.evaluate('''(row,top)=>{let e=row.parentElement;while(e){if(e.scrollHeight>e.clientHeight+20 && /(auto|scroll)/.test(getComputedStyle(e).overflowY)){e.scrollTop=top?0:e.scrollHeight;e.dispatchEvent(new Event('scroll'));return;}e=e.parentElement;}throw Error('Scrollable message container not found');}''',top)
    first=a.main.get_by_text(f'{prefix} 000',exact=True)
    deadline=time.monotonic()+60
    while time.monotonic()<deadline and not first.is_visible():
        scroll(True);a.page.wait_for_timeout(250)
    expect(first).to_be_visible();assert len(requests)>=2,'[BUSINESS] No multiple UI history pages loaded'
    visible=a.main.locator('[data-message-id]').evaluate_all('(rs)=>rs.map(r=>r.dataset.messageId)')
    assert len(visible)==len(set(visible)),'[BUSINESS] Duplicate visible history rows'
    scroll(False);expect(a.main.get_by_text(f'{prefix} {count-1:03}',exact=True)).to_be_visible()
    message_data.note('history_250',seeded_ids=sent,ui_cursor_requests=len(requests))
