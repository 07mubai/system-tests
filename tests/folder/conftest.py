import json,re,time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
import pytest
from playwright.sync_api import expect
from support.execution import close_context
from support.auth_api import require_success
from support.folder import FolderAPI,FolderPage,CaseData
from pages.login_page import LoginPage

@pytest.fixture(scope='session')
def folder_session(browser,runtime,settings):
    if not settings.ordinary_accounts:pytest.skip('[BLOCKED] No ordinary member configured for this URL')
    account=runtime.prepare_account(settings.folder_account(0))
    context=browser.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block')
    p=context.new_page();p.on('response',runtime.capture_response)
    lp=LoginPage(p,runtime).open();d=lp.assert_login(lp.password_login(account),account,open_app=False)
    assert not d.get('user',{}).get('admin_flag'), '[PRECONDITION] Folder owner must be an ordinary account'
    api=FolderAPI(runtime,d['access_token'])
    state=context.storage_state() # In memory only, never save authentication to disk.
    p.close() # Login page is no longer needed after capturing the authenticated state.
    roots=api.ok('GET','/spaces?limit=100')
    roots=roots.get('list',[]) if isinstance(roots,dict) else roots
    root=next(x for x in roots if str(x['id'])==account.home_space_id and str(x.get('owner_id'))==account.user_id and x.get('purpose')=='root' and x.get('anchor_type')=='account')
    yield {'api':api,'state':state,'home':str(root['id']),'account':account}
    close_context(context,runtime)

@pytest.fixture(scope="session")
def other_api(runtime,settings):
    if len(settings.ordinary_accounts)<2:pytest.skip('[BLOCKED] Second ordinary member account missing')
    a=settings.folder_account(1)
    if not a.user_id:
        runtime.prepare_account(a);d=runtime.sessions[-1]
    else:
        runtime.throttle.reserve()
        d=require_success(runtime.api.call('POST','/auth/login/contact',body={'contact':a.contact,'password':a.password}),'second account login')
        runtime.remember(d)
    return FolderAPI(runtime,d['access_token']),a

@pytest.fixture
def case_data(request,folder_session,runtime):
    case=request.node.get_closest_marker('case').args[0]
    suffix=re.sub('[^A-Za-z0-9]','',request.node.name)[-14:]
    name='QA'+datetime.now().strftime('%m%d%H%M%S')+case[-3:]+suffix[:3]
    api=folder_session['api'];d=api.ok('POST','/spaces',{'name':name,'parent_id':folder_session['home']})
    runtime.business_created=getattr(runtime,'business_created',0)+1
    directory=request.config._system_run_dir/re.sub('[^A-Za-z0-9_.-]','_',request.node.nodeid)
    directory.mkdir(parents=True,exist_ok=True)
    obj=CaseData(api,d['id'],name,directory);obj.persist()
    interrupted = False
    try:
        yield obj
    except BaseException:
        interrupted = True
        raise
    finally:
        setup_report=getattr(request.node,'rep_setup',None)
        incomplete=bool(setup_report and setup_report.passed and not getattr(request.node,'rep_call',None))
        if incomplete:
            obj.note('execution_incomplete',reason='No call result; preserve data from interrupted execution')
        failed=interrupted or incomplete or any(getattr(request.node,'rep_'+phase,None) and getattr(request.node,'rep_'+phase).failed for phase in ('setup','call','teardown'))
        obj.cleanup(failed)

@pytest.fixture
def folder_ui(browser,folder_session,case_data,request):
    context=browser.new_context(storage_state=folder_session['state'],locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block')
    p=context.new_page();p.set_default_timeout(12000);p.set_default_navigation_timeout(30000)
    ui_events=[];pending={}
    def disconnected(*_):
        ui_events.append({'kind':'browser_disconnected'})
    browser.on('disconnected',disconnected)
    p.on('crash',lambda *_: ui_events.append({'kind':'page_crashed'}))
    p.on('close',lambda *_: ui_events.append({'kind':'page_closed'}))
    def request_label(req):
        parsed=urlsplit(req.url)
        return {'method':req.method,'url':parsed.scheme+'://'+parsed.netloc+parsed.path,'resource_type':req.resource_type}
    def track_request(req):
        pending[id(req)]=request_label(req)
    def finish_request(req):
        pending.pop(id(req),None)
    def failed_request(req):
        ui_events.append({'kind':'request_failed',**request_label(req),'failure':req.failure})
        finish_request(req)
    p.on('request',track_request)
    p.on('requestfinished',finish_request)
    p.on('requestfailed',failed_request)
    p.on('pageerror',lambda err: ui_events.append({'kind':'page_error','message':str(err)}))
    p.on('response',lambda res: ui_events.append({'kind':'http_error','status':res.status,**request_label(res.request)}) if res.status>=400 else None)
    ui=FolderPage(p,on_tour_skipped=lambda control: case_data.note("onboarding_dismissed",control=control))
    try:
        p.goto(folder_session['api'].rt.settings.base_url,wait_until='domcontentloaded')
        expect(p.get_by_role('button',name='文件夹',exact=True)).to_be_visible(timeout=30000)
        opened_at=time.monotonic()
        p.get_by_role('button',name='文件夹',exact=True).click(timeout=30000)
        try:
            # A first app load can outlast 30s; wait for the same launch, without relaunching it.
            expect(ui.win, '[PRECONDITION] Folder app did not open within 60s').to_be_visible(timeout=60000)
        finally:
            case_data.note('folder_app_open_wait',elapsed_seconds=round(time.monotonic()-opened_at,3),timeout_ms=60000)
        ui.win.get_by_role('complementary').get_by_role('button',name='我的文件',exact=True).click(timeout=30000)
        ui.current_space_id=folder_session['home']
        ui.reload()
        search=ui.win.get_by_role('textbox',name='搜索空间内容',exact=True)
        # Search the dedicated root so virtualized home grids need not render every historical fixture.
        search.fill(case_data.name)
        expect(ui.card(case_data.name)).to_be_visible(timeout=30000)
        ui.enter(case_data.name)
        search.fill('')
        yield ui
    finally:
        try:
            failed=any(getattr(request.node,'rep_'+phase,None) and getattr(request.node,'rep_'+phase).failed for phase in ('setup','call','teardown'))
            if failed or not getattr(request.node,'rep_call',None):
                def capture_windows():
                    # Enumeration itself can fail after a browser disconnect.
                    for index,w in enumerate(p.locator('.ds-window').all()):
                        try:
                            w.screenshot(path=str(case_data.artifact_dir/f'app-{index}.png'),mask=[w.locator('input,textarea')],timeout=10000)
                        except Exception as error:
                            case_data.note('evidence_capture_failed',artifact=f'app-{index}.png',error_type=type(error).__name__,detail=str(error))
                # Each capture is independent; evidence failures must preserve the original error.
                captures={
                    'browser-diagnostics.json': lambda: (case_data.artifact_dir/'browser-diagnostics.json').write_text(
                        case_data.api.rt.settings.redactor.clean(json.dumps({'browser_connected':browser.is_connected(),'page_closed':p.is_closed(),
                            'events':ui_events,'pending_requests':list(pending.values())},ensure_ascii=False,indent=2)),encoding='utf-8'),
                    'startup-desktop.txt': lambda: (case_data.artifact_dir/'startup-desktop.txt').write_text(
                        case_data.api.rt.settings.redactor.clean(p.locator('body').aria_snapshot(timeout=10000)),encoding='utf-8'),
                    'failure.png': lambda: ui.screenshot(case_data.artifact_dir/'failure.png'),
                    'ui.txt': lambda: (case_data.artifact_dir/'ui.txt').write_text(
                        case_data.api.rt.settings.redactor.clean('\n'.join(x.aria_snapshot(timeout=10000) for x in p.locator('.ds-window').all())
                        +'\nDIALOGS\n'+'\n'.join(x.aria_snapshot(timeout=10000) for x in p.get_by_role('dialog').all())),encoding='utf-8'),
                    'app-windows': capture_windows,
                }
                for filename,capture in captures.items():
                    try:
                        capture()
                    except Exception as error:
                        case_data.note('evidence_capture_failed',artifact=filename,error_type=type(error).__name__,detail=str(error))
        finally:
            try:
                close_context(context,case_data.api.rt)
            finally:
                browser.remove_listener('disconnected',disconnected)
