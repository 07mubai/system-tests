"""Real message/project group receivers; ordinary accounts only."""
import json,re
import pytest
from playwright.sync_api import expect
from pages.login_page import LoginPage
from support.auth_api import require_success,result
from support.folder import FolderAPI,FolderPage
from tests.folder.test_folder_permissions import denied,pid

@pytest.fixture(scope='session')
def nonmember_api(runtime,settings):
    if len(settings.ordinary_accounts)<3:pytest.skip('[BLOCKED] Third ordinary member account missing')
    a=settings.folder_account(2)
    runtime.prepare_account(a)
    return FolderAPI(runtime,runtime.sessions[-1]['access_token'])

@pytest.fixture(scope='session')
def receiver_state(browser,other_api,runtime):
    _,a=other_api
    c=browser.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block')
    try:
        p=c.new_page();p.on('response',runtime.capture_response)
        lp=LoginPage(p,runtime).open();lp.assert_login(lp.password_login(a),a)
        skip=p.locator('.zl-tour-skip')
        try:expect(skip).to_be_visible(timeout=2500)
        except AssertionError:pass
        else:skip.click()
        return c.storage_state()
    finally:c.close()

def create_receiver_group(d,ui,kind,account):
    p=ui.page;name=d.name+kind
    candidates=d.api.ok('GET','/candidates?page=1&page_size=100')['list']
    candidate=next(x for x in candidates if str(x['target_id'])==account.user_id and x['target_type']=='user')
    label=candidate.get('alias_name') or candidate.get('nickname') or candidate.get('username')
    if kind=='message':
        p.get_by_role('button',name='消息',exact=True).click();w=p.locator('.ds-window[data-app-id="message"]').last
        w.get_by_role('button',name='创建',exact=True).click();p.get_by_role('menuitem',name='创建群组',exact=True).click()
        dlg=p.get_by_role('dialog',name='创建群组');dlg.get_by_role('textbox',name='群名字').fill(name)
        dlg.get_by_role('combobox',name='搜索姓名').fill(label);dlg.get_by_role('option').filter(has_text=label).click()
        with p.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/conversations')) as rr:
            dlg.get_by_role('button',name=re.compile(r'^创\s*建$')).click()
        conv=require_success(result(rr.value),'message UI create receiver group')
        cid=str(conv['id']);sid=str(conv['space_id']);d.conversations.append(cid);d.conversation_spaces[cid]=sid;d.spaces.append(sid);d.persist()
        space=d.api.ok('GET',f'/spaces/{sid}');gid=str(space['group_id']);d.groups.append(gid);d.persist()
        expect(dlg).not_to_be_visible()
    else:
        project=d.api.ok('POST','/projects',{'project_name':name,'project_desc':'Dedicated group share fixture','git_from':'manual'})
        project_id=str(project['id']);gid=str(project['group_id']);d.projects.append(project_id);d.persist()
        d.note('project_fixture',creation='API manual Git setup; UI member invitation follows',project_id=project_id,group_id=gid)
        p.get_by_role('button',name='项目',exact=True).click();w=p.locator('.ds-window[data-app-id="project"]').last
        expect(w.get_by_text(name,exact=True).first).to_be_visible(timeout=30000);w.get_by_text(name,exact=True).first.click()
        w.get_by_role('button',name='环境',exact=True).click();w.get_by_role('tab',name='成员',exact=True).click()
        w.get_by_role('button',name='邀请成员',exact=True).click();dlg=p.get_by_role('dialog',name='邀请成员')
        dlg.get_by_role('combobox').first.fill(label)
        p.locator('.ant-select-item-option').filter(has=p.get_by_text(label,exact=True)).click()
        dlg.get_by_role('combobox').first.press('Escape')
        with p.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/members')) as rr:
            dlg.get_by_role('button',name=re.compile(r'^邀\s*请$')).click()
        require_success(result(rr.value),'project UI invite receiver');expect(dlg).not_to_be_visible()
    w.screenshot(path=str(d.artifact_dir/(kind+'-members.png')),mask=[w.locator('input,textarea')])
    w.get_by_role('button',name='关闭',exact=True).click()
    d.note('receiver_group_created',kind_of_group=kind,group_id=gid,receiver_alias=account.alias)
    return gid,name

def refresh_shared(receiver):
    # The shared root has no background context menu. Refresh through a real navigation.
    p=receiver.page;p.reload(wait_until='domcontentloaded')
    expect(p.get_by_role('button',name='文件夹',exact=True)).to_be_visible(timeout=30000)
    p.get_by_role('button',name='文件夹',exact=True).click()
    receiver.win.get_by_role('complementary').get_by_role('button',name='与我共享',exact=True).click()
    expect(receiver.win.get_by_role('navigation',name='空间路径')).to_contain_text('与我共享')

@pytest.mark.case('FOLDER-021')
@pytest.mark.parametrize('kind',['message','project'])
def test_group_receiver_folder_and_file(case_data,folder_ui,other_api,nonmember_api,receiver_state,browser,kind):
    d=case_data;ui=folder_ui;other,account=other_api
    gid,group_name=create_receiver_group(d,ui,kind,account)
    file=d.upload('group-share.md',('Real group share '+d.name).encode());file_id=pid(file)
    child=d.folder('group-folder');sid=str(child['id']);nested=d.upload('nested.md',('Nested group share '+d.name).encode(),space=sid);nested_id=pid(nested)
    ui.reload()
    ctx=browser.new_context(storage_state=receiver_state,locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block')
    rp=ctx.new_page();rp.set_default_timeout(12000);rp.goto(d.api.rt.settings.base_url,wait_until='domcontentloaded')
    try:
        expect(rp.get_by_role('button',name='文件夹',exact=True)).to_be_visible(timeout=30000);rp.get_by_role('button',name='文件夹',exact=True).click();receiver=FolderPage(rp)
        for target,name,path,production in [('folder','group-folder',f'/spaces/{sid}',nested_id),('file','group-share.md',f'/resources/production/{file_id}',file_id)]:
            denied(other.call('POST','/files/read',{'production_id':production}),'Group member read before grant')
            denied(nonmember_api.call('POST','/files/read',{'production_id':production}),'Nonmember read before grant')
            ui.card(name).click(button='right');p=ui.page
            p.get_by_role('menuitem',name='分享...',exact=True).hover();p.get_by_role('menuitem',name='组',exact=True).click()
            dlg=p.get_by_role('dialog',name='添加允许访问组');combo=dlg.get_by_role('combobox',name=re.compile('访问对象'));combo.fill(group_name)
            p.locator('.ant-select-item-option').filter(has=p.get_by_text(re.compile(re.escape(group_name)))).click()
            combo.press('Escape')
            dlg.get_by_role('checkbox',name='编辑',exact=True).uncheck()
            with p.expect_response(lambda r:r.request.method=='PUT' and r.url.endswith(path+'/whitelist')) as rr:
                dlg.get_by_role('button',name='添加允许访问',exact=True).click()
            require_success(result(rr.value),'UI group whitelist');expect(dlg).not_to_be_visible()
            rules=d.api.ok('GET',path+'/whitelist');rules=rules.get('list',[]) if isinstance(rules,dict) else rules
            assert any(x['subject_type']=='group' and str(x['subject_id'])==gid for x in rules),'[PRODUCT] Group grant not stored'
            assert d.name in json.dumps(other.read(production)),'[PRODUCT] Member cannot read actual shared content'
            denied(nonmember_api.call('POST','/files/read',{'production_id':production}),'Nonmember gained group access')
            denied(other.call('PATCH',f'/productions/{production}',{'file_name':'unauthorized.md'}),'Read-only group receiver modified file')
            refresh_shared(receiver)
            expect(receiver.card(name)).to_be_visible(timeout=30000)
            receiver.screenshot(d.artifact_dir/(target+'-receiver-shared.png'))
            if target=='folder':
                receiver.enter(name);expect(receiver.card('nested.md')).to_be_visible(timeout=15000)
                receiver.win.get_by_role('complementary').get_by_role('button',name='与我共享',exact=True).click()
            d.api.ok('DELETE',path+f'/whitelist/group/{gid}')
            denied(other.call('POST','/files/read',{'production_id':production}),'Revoked group receiver still reads')
            refresh_shared(receiver);expect(receiver.card(name)).to_have_count(0,timeout=15000)
            d.note('group_share_verified',group_kind=kind,group_id=gid,target=target,member_read=True,nonmember_denied=True,write_denied=True,receiver_ui=True,revoked=True)
    except Exception:
        receiver.screenshot(d.artifact_dir/'receiver-failure.png')
        (d.artifact_dir/'receiver-ui.txt').write_text(d.api.rt.settings.redactor.clean(receiver.win.aria_snapshot()),encoding='utf8')
        raise
    finally:ctx.close()
