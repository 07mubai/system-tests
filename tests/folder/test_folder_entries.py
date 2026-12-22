"""Other entry points, preference restoration, and actual directory-picker capability."""
import json
from pathlib import Path
import pytest
from playwright.sync_api import expect
from pages.login_page import LoginPage
from support.folder import FolderPage
from support.app_prerequisites import ensure_open_handler
from support.auth_api import require_success,result
pytestmark=[pytest.mark.folder,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

@pytest.mark.case('FOLDER-015')
def test_default_open_app_persist_and_restore(case_data,folder_ui):
    d=case_data;ui=folder_ui;p=ui.page
    ensure_open_handler(d,'wordcraft','txt')
    path='/apps/file-defaults?match_type=extension&match_value=txt&role=open'
    original=d.api.ok('GET',path)
    d.upload('preference.txt',b'Default app regression');ui.reload()
    ui.menu('preference.txt','打开方式');p.get_by_role('menuitem',name='设置默认应用…',exact=True).click()
    settings=p.locator('.ds-window[data-app-id="system"]').last
    expect(settings.get_by_role('combobox',name='文件类型',exact=True)).to_be_visible(timeout=15000)
    expect(settings.get_by_role('button',name='保存默认应用',exact=True)).to_be_visible(timeout=15000)
    handlers=d.api.ok('GET','/apps/file-handlers?space_id=0')
    candidates=[h for h in handlers if 'open' in (h.get('roles') or []) and
                'txt' in [ext.lower().lstrip('.') for ext in (h.get('extensions') or [])]]
    installed=d.api.ok('GET','/apps/installed?space_id=0')
    installed_summary=[{k:app.get(k) for k in ('app_key','app_name','installation_id','source_type','runtime_available')} for app in installed]
    d.note('default_app_candidates',registered_handlers=handlers,txt_open_candidates=candidates,installed_apps=installed_summary)
    assert candidates, '[ENVIRONMENT] No registered TXT open handlers for this account; Application selector is absent'
    ordered=sorted(candidates,key=lambda h:(-int(h.get('priority') or 0),h['app_name'],h['handler_id']))
    effective=original or ordered[0]
    alternatives=[h for h in ordered if (str(h['app_id']),h['handler_id']) !=
                  (str(effective['app_id']),effective['handler_id'])]
    assert alternatives, '[PRECONDITION] Default-app switching requires two registered TXT open handlers'
    target=alternatives[0]
    d.note('default_app_switch_target',original=original,effective=effective,target=target)
    changed=False
    try:
        settings.get_by_role('combobox',name='文件类型',exact=True).fill('txt')
        p.locator('.ant-select-item-option').filter(has_text='.txt').click()
        settings.get_by_role('combobox',name='应用',exact=True).click()
        p.locator('.ant-select-dropdown:visible .ant-select-item-option').filter(has_text=target['app_name']).click()
        with p.expect_response(lambda r:'/apps/file-defaults' in r.url and r.request.method=='PUT') as cap:
            settings.get_by_role('button',name='保存默认应用',exact=True).click()
        changed=True;selected=require_success(result(cap.value),'save default app')
        assert str(selected['app_id'])==str(target['app_id']) and selected['handler_id']==target['handler_id'], '[PRODUCT] Saved default differs from selected handler'
        persisted=d.api.ok('GET',path)
        assert persisted['app_id']==selected['app_id'] and persisted['handler_id']==selected['handler_id'],'[PRODUCT] Default preference did not persist'
        settings.get_by_role('button',name='关闭',exact=True).click()
        ui.menu('preference.txt','打开')
        # Opening must launch the selected application; record actual destination.
        expect(p.locator(f'.ds-window[data-app-id="{target["app_key"]}"]').last).to_be_visible(timeout=30000)
        d.note('default_app_changed',selected=selected)
    finally:
        if changed:
            if original:d.api.ok('PUT',path,{'app_id':original['app_id'],'handler_id':original['handler_id']})
            else:d.api.ok('DELETE',path)
            assert d.api.ok('GET',path)==original,'[PRODUCT] Original preference restoration failed'
            d.note('preference_restored',restored=True)

@pytest.mark.case('FOLDER-025')
def test_recent_open_and_project_entry(case_data,folder_ui):
    d=case_data;ui=folder_ui
    name=d.name+'.txt';d.upload(name,b'Recent and shared entry regression');ui.reload()
    p=ui.page
    ui.menu(name,'打开方式');p.get_by_role('menuitem',name='云文档',exact=True).click()
    opened=p.locator('.ds-window[data-app-id="cloud-doc"]').last
    expect(opened).to_be_visible(timeout=30000)
    # Wait for the document itself: a window can appear before its initial load finishes.
    expect(opened.locator('.view-lines')).to_contain_text('Recent and shared entry regression',timeout=60000)
    opened.get_by_role('button',name='关闭',exact=True).click()
    try:
        expect(opened).not_to_be_visible(timeout=3000)
    except AssertionError:
        dialog=p.get_by_role('dialog',name='有未保存的更改',exact=True)
        expect(dialog).to_be_visible(timeout=5000)
        d.note('close_confirmation_after_read',action='discard_unchanged_draft')
        dialog.get_by_role('button',name='放弃更改',exact=True).click()
        expect(opened).not_to_be_visible()
    assert d.api.download(d.api.files(d.root)[0])==b'Recent and shared entry regression', '[PRODUCT] Opening and closing changed file content'
    ui.win.get_by_role('button',name='最近使用',exact=True).click()
    expect(ui.card(name)).to_be_visible(timeout=30000)
    ui.win.get_by_role('button',name='项目文件',exact=True).click()
    d.note('project_entry',snapshot=ui.win.aria_snapshot(),limitation='Entry only; dedicated project ownership/write fixture not supplied')

@pytest.mark.case('FOLDER-025')
@pytest.mark.requires_members(2)
def test_receiver_shared_entry(case_data,folder_ui,other_api,browser,runtime):
    d=case_data;other,account=other_api
    name=d.name+'.txt';d.upload(name,b'Receiver shared entry regression')
    d.api.ok('PUT',f'/spaces/{d.root}/whitelist',{'subject_type':'user','subject_id':account.user_id,'perm_mask':'r'})
    ctx=browser.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block')
    try:
        p=ctx.new_page();p.on('response',runtime.capture_response);lp=LoginPage(p,runtime).open();lp.assert_login(lp.password_login(account),account,open_app=False)
        p.get_by_role('button',name='文件夹',exact=True).click();receiver=FolderPage(p,on_tour_skipped=lambda control: d.note('onboarding_dismissed',session='receiver',control=control))
        expect(receiver.win).to_be_visible(timeout=30000)
        receiver.win.get_by_role('button',name='与我共享',exact=True).click(timeout=30000)
        # Shared grids are virtualized; search renders the target even after historical fixtures fill the first screen.
        receiver.search_box.fill(d.name)
        expect(receiver.card(d.name)).to_be_visible(timeout=30000)
        receiver.enter(d.name)
        receiver.search_box.fill('')
        expect(receiver.card(name)).to_be_visible();d.note('receiver_shared_ui',visible=True)
    except Exception:
        try:
            if 'receiver' in locals():
                receiver.win.screenshot(path=str(d.artifact_dir/'receiver-failure.png'),mask=[receiver.win.locator('input,textarea')])
            (d.artifact_dir/'receiver-ui.txt').write_text(d.api.rt.settings.redactor.clean(p.locator('body').aria_snapshot()),encoding='utf-8')
        except Exception:
            d.note('receiver_evidence_unavailable')
        raise
    finally:ctx.close()

@pytest.mark.case('FOLDER-026')
def test_real_local_directory_picker(case_data,folder_ui):
    d=case_data;ui=folder_ui;p=ui.page
    sample=d.artifact_dir/'local-fixture';sample.mkdir();(sample/'nested').mkdir();(sample/'sample.txt').write_text('Local directory real content '+d.name,encoding='utf-8')
    ui.win.get_by_role('button',name='本地文件',exact=True).click()
    d.note('local_entry',snapshot=ui.win.aria_snapshot(),picker_available=p.evaluate('typeof showDirectoryPicker === "function"'))
    button=ui.win.get_by_role('button',name='选择本地文件夹',exact=True)
    expect(button).to_be_visible(timeout=15000)
    events=[]
    cdp=p.context.new_cdp_session(p)
    cdp.send('Page.enable',{'enableFileChooserOpenedEvent':True})
    cdp.send('Page.setInterceptFileChooserDialog',{'enabled':True})
    cdp.on('Page.fileChooserOpened',lambda event:events.append(event))
    try:
        import time
        button.click()
        deadline=time.monotonic()+10
        while not events and time.monotonic()<deadline:p.wait_for_timeout(50)
        assert events, '[DRIVER] Native chooser event was not observed'
        d.note('native_directory_picker_driver',browser=p.context.browser.version,events=events,
               path_binding_available=any('backendNodeId' in event for event in events),
               explanation='CDP intercepted the native picker; the browser cancels showDirectoryPicker with AbortError. The protocol event has no file input node for set_files. No picker or handle was replaced.')
        ui.win.screenshot(path=str(d.artifact_dir/'local-picker.png'))
        pytest.skip('[BLOCKED] Real native picker opened; Playwright/CDP interception cancels it without an input node for directory binding. Directory authorization, listing, nested navigation and real content reading still require a supported native driver or manual selection.')
    finally:
        cdp.send('Page.setInterceptFileChooserDialog',{'enabled':False})
        cdp.detach()
