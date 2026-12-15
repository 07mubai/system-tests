import re, uuid
import pytest
from playwright.sync_api import expect
from pages.login_page import LoginPage
from support.execution import close_context
from support.message import MessageAPI, MessagePage, MessageData, rows

@pytest.fixture(scope='session')
def message_accounts(browser,runtime,settings):
    result=[]
    if not settings.ordinary_accounts:pytest.skip("[BLOCKED] No ordinary member configured for this URL")
    for i in range(min(2,len(settings.ordinary_accounts))):
        a=runtime.prepare_account(settings.folder_account(i))
        ctx=browser.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block',reduced_motion='reduce')
        p=ctx.new_page();p.on('response',runtime.capture_response)
        lp=LoginPage(p,runtime).open();auth=lp.assert_login(lp.password_login(a),a,open_app=False)
        assert not auth.get('user',{}).get('admin_flag'),'[PRECONDITION] Must use ordinary test accounts'
        result.append({'account':a,'name':auth['user'].get('nickname') or auth['user'].get('name') or a.username,'api':MessageAPI(runtime,auth['access_token']),'state':ctx.storage_state()})
        close_context(ctx,runtime)
    yield result

@pytest.fixture
def message_data(request,message_accounts):
    api=message_accounts[0]['api'];name='QAM'+request.node.get_closest_marker('case').args[0][-3:]+uuid.uuid4().hex[:9]
    root=api.ok('POST','/spaces',{'name':name,'parent_id':message_accounts[0]['account'].home_space_id})
    directory=request.config._system_run_dir/re.sub('[^A-Za-z0-9_.-]','_',request.node.nodeid)
    directory.mkdir(parents=True,exist_ok=True)
    data=MessageData(api,root['id'],name,directory);data.persist()
    yield data
    failed=any(getattr(request.node,'rep_'+phase,None) and (getattr(request.node,'rep_'+phase).failed or (getattr(request.node,'rep_'+phase).skipped and '[BLOCKED]' in str(getattr(request.node,'rep_'+phase).longrepr))) for phase in ('setup','call'))
    data.cleanup(failed)

@pytest.fixture
def message_clients(browser,message_accounts,message_data,request):
    clients=[];contexts=[];setup_failed=False
    def disconnected(*_):
        message_data.note('browser_disconnected',nodeid=request.node.nodeid)
    browser.on('disconnected',disconnected)
    try:
        for account in message_accounts:
            ctx=browser.new_context(storage_state=account['state'],locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block',reduced_motion='reduce')
            contexts.append(ctx);p=ctx.new_page();p.set_default_timeout(30000);p.set_default_navigation_timeout(30000)
            p.on('response',account['api'].rt.capture_response)
            p.on('crash',lambda page:message_data.note('page_crashed',url=page.url))
            p.on('close',lambda page:message_data.note('page_closed',url=page.url,browser_connected=browser.is_connected()))
            ui=MessagePage(p,account['api'],message_data);clients.append(ui)
            ui.open_desktop()
        yield clients
    except Exception:
        setup_failed=True
        raise
    finally:
        failed=setup_failed or any(getattr(request.node,'rep_'+phase,None) and (getattr(request.node,'rep_'+phase).failed or (getattr(request.node,'rep_'+phase).skipped and '[BLOCKED]' in str(getattr(request.node,'rep_'+phase).longrepr))) for phase in ('setup','call'))
        if failed:
            for i,ui in enumerate(clients):
                try:
                    ui.capture_startup(f'ui-{i}')
                    windows=ui.page.locator('.ds-window')
                    text='\n'.join(w.aria_snapshot() for w in windows.all())+'\nDIALOGS\n'+'\n'.join(d.aria_snapshot() for d in ui.page.get_by_role('dialog').all())
                    (message_data.artifact_dir/f'ui-{i}.txt').write_text(ui.api.rt.settings.redactor.clean(text),encoding='utf-8')
                    for j,w in enumerate(windows.all()):
                        masks=[w.locator('input,textarea,[contenteditable=true]')]
                        for account in message_accounts:
                            if account['account'].username:masks.append(w.get_by_text(account['account'].username,exact=True))
                        w.screenshot(path=str(message_data.artifact_dir/f'ui-{i}-app-{j}.png'),mask=masks)
                except Exception as e:message_data.note('evidence_capture_failed',error=type(e).__name__)
        try:
            for ctx in contexts:close_context(ctx,message_data.api.rt)
        finally:
            browser.remove_listener('disconnected',disconnected)

@pytest.fixture
def group(message_data,message_accounts):
    return message_data.group(message_accounts[1]['account'])

@pytest.fixture
def pair(message_clients,group):
    a,b=message_clients;a.open(group);b.open(group)
    return a,b,group

@pytest.fixture
def agent_chat(message_clients):
    ui=message_clients[0];agent,conv=ui.agent()
    return ui,agent,conv

@pytest.fixture
def super_agent_chat(message_clients,message_data):
    """Foreground operations use the user's super Agent; preserve existing history."""
    ui=message_clients[0];d=message_data
    agent=ui.api.ok('GET','/agents/super')
    before={str(c['id']) for c in rows(ui.api.ok('GET','/conversations'))}
    conv=ui.api.ok('POST','/conversations',{
        'conversation_type':'single','member_type':'agent','member_id':str(agent['id'])})
    # Only newly created test conversations belong to the cleanup ledger.
    if str(conv['id']) not in before:
        d.singles.append(str(conv['id']));d.single_spaces[str(conv['id'])]=str(conv['space_id'])
        d.spaces.append(str(conv['space_id']));d.persist()
    if ui.api.messages(conv['id']).get('active_turns'):
        pytest.skip('[BLOCKED] User super Agent has an active turn; preserve ongoing work')
    ui.open(conv)
    new_topic=ui.win.get_by_role('button',name='开启新话题',exact=True)
    # Read the persisted tail before acting: the composer appears before its
    # message history is hydrated, briefly presenting an enabled button.
    history=rows(ui.api.messages(conv['id']))
    latest=max(history,key=lambda m:int(m['message_id'])) if history else None
    if latest and latest.get('topic_flag')==1:
        expect(new_topic).to_be_disabled(timeout=15000)
        d.note('existing_empty_super_topic_reused',conversation_id=str(conv['id']),message_id=str(latest['message_id']))
    else:
        expect(new_topic).to_be_enabled(timeout=15000)
        new_topic.click()
    expect(ui.main.get_by_text('用户开启了新话题',exact=True).last).to_be_visible(timeout=15000)
    d.note('agent_identity_selected',kind_agent='super',agent_id=str(agent['id']),
           conversation_id=str(conv['id']),existing_conversation=str(conv['id']) in before,
           reason='Foreground capability is provided by the user super Agent by product design')
    yield ui,agent,conv
    # Cancel only turns triggered by this test; never cancel older user work.
    triggers={str(n['response']['message_id']) for n in d.notes
              if n['kind']=='message_sent' and n.get('conversation_id')==str(conv['id'])}
    for turn in ui.api.messages(conv['id']).get('active_turns',[]):
        if str(turn.get('message_id')) in triggers and str(turn.get('agent_id'))==str(agent['id']):
            receipt=ui.api.ok('POST',f'/conversations/{conv["id"]}/agent-reply/cancel',{
                'message_id':str(turn['message_id']),'agent_id':str(agent['id'])})
            d.note('test_super_turn_cancelled',conversation_id=str(conv['id']),
                   message_id=str(turn['message_id']),receipt=receipt)

@pytest.fixture(scope='session')
def message_role_accounts(browser,runtime,settings,message_accounts):
    """Authenticate supplied roles once. Never change an account's organization."""
    cache={}
    def load(kind,allow_existing=False):
        cache_key=(kind,allow_existing)
        if cache_key in cache:return cache[cache_key]
        if kind=='cross' and settings.enterprise_scope=='single':
            pytest.skip('[NOT_APPLICABLE] Single enterprise profile excludes cross-enterprise branches')
        if kind=='admin':
            try:account=settings.permission_cleanup_account()
            except ValueError:pytest.skip('[BLOCKED] No supplied superadmin account')
        else:
            candidates=[a for a in settings.accounts if ('游客' in a.role if kind=='guest' else '部门成员' in a.role and a.alias not in [x['account'].alias for x in message_accounts])]
            if not candidates:pytest.skip('[BLOCKED] No supplied '+kind+' account; existing accounts will not be converted')
            if kind=='cross':
                friends=rows(message_accounts[0]['api'].ok('GET','/contacts/friends'))
                sent=rows(message_accounts[0]['api'].ok('GET','/contacts/friend-requests/sent'))
                def related(uid):
                    return any(str(x.get('target_id') or x.get('user_id') or x.get('friend_id'))==uid for x in friends) or any(str(x.get('target_id'))==uid and x.get('status')=='pending' for x in sent)
                account=None
                for candidate in candidates:
                    runtime.prepare_account(candidate)
                    if not related(str(candidate.user_id)):
                        account=candidate;break
                if account is None and allow_existing:
                    account=next((c for c in candidates if any(str(x.get('target_id') or x.get('user_id') or x.get('friend_id'))==str(c.user_id) for x in friends)),None)
                if account is None:pytest.skip('[BLOCKED] All supplied cross-scope members have a preexisting friendship/request; preserve relations')
            else:account=candidates[0]
        runtime.prepare_account(account)
        ctx=browser.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block',reduced_motion='reduce')
        try:
            page=ctx.new_page();page.on('response',runtime.capture_response)
            lp=LoginPage(page,runtime).open();auth=lp.assert_login(lp.password_login(account),account,open_app=False)
            user=auth['user']
            entry={'account':account,'name':user.get('nickname') or user.get('name') or account.username,'user':user,'api':MessageAPI(runtime,auth['access_token']),'state':ctx.storage_state()}
            if kind=='admin':assert user.get('admin_flag'),'[PRECONDITION] Supplied role is not superadmin'
            if kind=='guest':assert not user.get('department_id') and not user.get('company_id'),'[PRECONDITION] Guest has organization binding'
            cache[cache_key]=entry
            return entry
        finally:close_context(ctx,runtime)
    return load
