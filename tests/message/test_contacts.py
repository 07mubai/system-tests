"""Contacts use dedicated accounts and restore the original follow relation."""
import re
import pytest
from playwright.sync_api import expect
from support.message import rows
from support.auth_api import result, require_success
from support.message_extended import wait

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

def contacts(ui,section):
    if section=='AI 同事':
        ui.navigate(section)
        return
    ui.navigate('通讯录')
    nav=ui.win.get_by_role('navigation',name='通讯录',exact=True)
    if section in ('我创建的','其他同事'):
        colleagues=nav.get_by_role('button',name='AI 同事',exact=True)
        if colleagues.get_attribute('aria-expanded')!='true':colleagues.click()
    nav.get_by_role('button',name=re.compile(r'^'+re.escape(section)+r'(?:\s*\d+)?$')).click()

def profile(ui,name):
    contacts(ui,'企业成员')
    ui.win.get_by_role('button',name=re.compile(r'.+（\d+）$')).first.click()
    ui.win.get_by_role('button').filter(has_text=name).first.click()
    tip=ui.page.get_by_role('tooltip').last
    expect(tip).to_contain_text(name)
    return tip

def targets(data,uid):
    return [x for x in rows(data) if str(x.get('target_id'))==str(uid)]

@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-002')
def test_organization_breadcrumb_member_profile_and_contact_sections(message_clients,message_accounts,message_data):
    a,b=message_clients;contacts(a,'企业成员')
    root=a.win.get_by_role('button',name=re.compile(r'.+（\d+）$')).first
    title=re.sub(r'（\d+）$','',root.inner_text());root.click()
    expect(a.win.get_by_role('navigation').last).to_contain_text(title)
    expect(a.win.get_by_role('button').filter(has_text=message_accounts[1]['name']).first).to_be_visible()
    expect(a.win.get_by_text('负责人',exact=True).first).to_be_visible()
    child=a.win.get_by_role('button',name=re.compile(r'.+（\d+）$')).first
    if child.count():
        child.click();expect(a.win.get_by_role('navigation').last).to_contain_text(title)
    for section in ('AI 同事','我创建的','其他同事','群聊','我的关注','我的朋友','新的朋友','关注我的人'):
        contacts(a,section)
        message_data.note('contacts_section_opened',section=section)
    profile(a,message_accounts[1]['name'])

@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-003')
def test_friend_request_revoke_accept_bidirectional_and_remove(message_clients,message_accounts,message_data):
    a,b=message_clients;uid=message_accounts[1]['account'].user_id;owner=message_accounts[0]['account'].user_id
    def verify_friends():
        for ui,peer,peer_id in ((a,message_accounts[1],uid),(b,message_accounts[0],owner)):
            contacts(ui,'我的朋友')
            expect(ui.win.get_by_text(peer['name'],exact=True).first).to_be_visible(timeout=15000)
            wait(ui,lambda:targets(ui.api.ok('GET','/contacts/friends'),peer_id),'Accepted friend missing from persisted friend list')
            message_data.note('friend_visible_in_my_friends',friend_id=str(peer_id),friend_name=peer['name'])
            ui.win.screenshot(path=str(message_data.artifact_dir/('friends-'+str(peer_id)+'.png')))
    if targets(a.api.ok('GET','/contacts/friends'),uid):
        verify_friends()
        message_data.note('existing_friendship_preserved',coverage='Both accounts: Contacts / My friends; request/revoke/remove not repeated on baseline relation')
        return
    existing=targets(a.api.ok('GET','/contacts/friend-requests/sent'),uid)
    if any(x.get('status')=='pending' for x in existing):pytest.skip('[BLOCKED] A pending request already exists; preserve it')
    def request_ui():
        contacts(a,'新的朋友');a.win.get_by_role('button',name='添加好友',exact=True).click()
        d=a.page.get_by_role('dialog').last
        d.get_by_role('textbox',name='搜索手机号或邮箱邀请',exact=True).fill(message_accounts[1]['account'].contact)
        d.get_by_role('button',name=re.compile(r'^搜\s*索$')).click()
        d.get_by_text(message_accounts[1]['name'],exact=True).click()
        with a.page.expect_response(lambda r:r.url.endswith('/contacts/friend-requests') and r.request.method=='POST') as pending:
            d.get_by_role('button',name=re.compile(r'^完\s*成$')).click()
        data=require_success(result(pending.value),'UI friend request')
        rid=str(data.get('relation_id') or data.get('id'))
        message_data.relationships.append({'delete_path':'/contacts/friend-requests/'+rid});message_data.persist()
        return rid
    first=request_ui()
    assert any(str(x.get('relation_id') or x.get('id'))==first for x in rows(b.api.ok('GET','/contacts/friend-requests')))
    a.api.ok('DELETE','/contacts/friend-requests/'+first)
    message_data.relationships.remove({'delete_path':'/contacts/friend-requests/'+first})
    assert not any(str(x.get('relation_id') or x.get('id'))==first for x in rows(b.api.ok('GET','/contacts/friend-requests')))
    # Revocation invalidates persisted state; reload before starting a new request.
    # Immediate same-page resend is separately recorded as a stale UI state.
    a.page.reload(wait_until='domcontentloaded');a.launch()
    second=request_ui();b.page.reload(wait_until='domcontentloaded');b.launch();contacts(b,'新的朋友')
    row=b.win.get_by_role('listitem').filter(has_text=message_accounts[0]['name'])
    with b.page.expect_response(lambda r:'/contacts/friend-requests/' in r.url and r.request.method in ('POST','PUT')) as accepted:
        row.get_by_role('button',name=re.compile(r'^接\s*受$')).click()
    require_success(result(accepted.value),'UI accept friend request')
    message_data.relationships.append({'delete_path':'/contacts/friends/user/'+str(uid)});message_data.persist()
    verify_friends()
    a.api.ok('DELETE','/contacts/friends/user/'+str(uid))
    assert not targets(a.api.ok('GET','/contacts/friends'),uid)
    assert not targets(b.api.ok('GET','/contacts/friends'),owner)
    message_data.relationships.clear();message_data.persist()

@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-004')
def test_profile_follow_both_directions_and_installed_app_list(message_clients,message_accounts,message_data):
    a,b=message_clients;uid=message_accounts[1]['account'].user_id;owner=message_accounts[0]['account'].user_id
    initially_following=bool(targets(a.api.ok('GET','/contacts/following'),uid))
    message_data.note('follow_baseline',target_user_id=uid,initially_following=initially_following)

    def set_follow_ui(follow):
        a.page.keyboard.press('Escape')
        tip=profile(a,message_accounts[1]['name'])
        method='POST' if follow else 'DELETE'
        with a.page.expect_response(lambda r:r.request.method==method and (r.url.endswith('/contacts/follow') if follow else '/contacts/follow/user/'+str(uid) in r.url)) as pending:
            tip.get_by_role('button',name=re.compile(r'^关\s*注$' if follow else r'^取\s*关$')).click()
        require_success(result(pending.value),'UI follow' if follow else 'UI unfollow')
        assert bool(targets(a.api.ok('GET','/contacts/following'),uid))==follow,'[BUSINESS] Follow state did not persist'
        followers=rows(b.api.ok('GET','/contacts/followers'))
        receiver_has_follower=any(str(x.get('owner_id') or x.get('user_id') or x.get('follower_id') or x.get('target_id'))==str(owner) for x in followers)
        assert receiver_has_follower==follow,'[BUSINESS] Receiver follower list disagrees with sender follow state'
        message_data.note('follow_changed_from_ui',target_user_id=uid,following=follow)

    try:
        if initially_following:set_follow_ui(False)
        set_follow_ui(True)
        a.page.keyboard.press('Escape');contacts(a,'我的关注');expect(a.win).to_contain_text(message_accounts[1]['name'])
        tip=profile(a,message_accounts[1]['name'])
        installed=a.api.ok('GET',f'/apps/users/{uid}/installed')
        message_data.note('installed_applications_response',target_user_id=uid,applications=installed)
        # The app panel is a nested popover; keep the profile trigger scoped to
        # the outer card and accept the documented empty state when appropriate.
        tip=a.page.get_by_role('tooltip').filter(has=a.page.get_by_role('button',name='他安装的应用',exact=True))
        tip.get_by_role('button',name='他安装的应用',exact=True).hover()
        apps=rows(installed)
        listing=a.page.get_by_role('tooltip').filter(has=a.page.get_by_role('listitem')) if apps else a.page.get_by_role('tooltip').filter(has_text='暂无可见的应用')
        try:
            expect(listing).to_be_visible()
            if apps:
                expect(listing.get_by_role('listitem')).to_have_count(len(apps))
                for app in apps:
                    app_name=app.get('app_name') or app.get('name')
                    if app_name:expect(listing).to_contain_text(app_name)
            else:
                expect(listing).to_contain_text('暂无可见的应用')
        except Exception:
            snapshot=a.api.rt.settings.redactor.clean(a.page.locator('body').aria_snapshot())
            (message_data.artifact_dir/'installed-apps-at-failure.txt').write_text(snapshot,encoding='utf-8')
            message_data.note('installed_app_hover_failed',target_user_id=uid,expected_app_count=len(apps))
            raise
        message_data.note('installed_applications_observed',target_user_id=uid,applications=installed)
        set_follow_ui(False)
    finally:
        # Restore shared account state even when an assertion fails; retain the evidence.
        current=bool(targets(a.api.ok('GET','/contacts/following'),uid))
        if current!=initially_following:set_follow_ui(initially_following)
        restored=bool(targets(a.api.ok('GET','/contacts/following'),uid))==initially_following
        message_data.note('follow_baseline_restored',target_user_id=uid,initially_following=initially_following,restored=restored)
        assert restored,'[CLEANUP] Failed to restore initial follow relation'

@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-005')
def test_dedicated_agent_single_reuses_conversation_and_delete_contract(agent_chat,message_data,message_accounts):
    ui,agent,c=agent_chat
    again=ui.api.ok('POST','/conversations',{'conversation_type':'single','member_type':'agent','member_id':str(agent['id'])})
    assert str(again['id'])==str(c['id']),'[BUSINESS] Opening same single produced duplicate conversation'
    assert any(str(x['member_id'])==str(agent['id']) for x in ui.api.ok('GET',f'/conversations/{c["id"]}/members'))
    group=message_data.group(message_accounts[1]['account'])
    ui.api.denied('DELETE',f'/conversations/{group["id"]}')
    assert ui.api.conversation(group['id'])
    ui.api.ok('DELETE',f'/conversations/{c["id"]}');message_data.deleted_singles.append(str(c['id']))
    assert not any(str(x['id'])==str(c['id']) for x in rows(ui.api.ok('GET','/conversations')))
