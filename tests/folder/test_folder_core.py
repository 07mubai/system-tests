import hashlib,json,re,time
import pytest
from playwright.sync_api import expect
from support.auth_api import require_denied,result,require_success

pytestmark=[pytest.mark.folder,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

def pid(f):return str(f['production_id'])
def file_names(d,space=None):return [x['file_name'] for x in d.api.files(space or d.root)]
def wait_until(fn,purpose,timeout=90,page=None):
    end=time.monotonic()+timeout;value=None
    while time.monotonic()<end:
        value=fn()
        if value:return value
        if page:page.wait_for_timeout(1000)
        else:time.sleep(1)
    raise AssertionError('Timed out waiting for '+purpose)

@pytest.mark.case('FOLDER-001')
def test_navigation_breadcrumb_history(case_data,folder_ui):
    d=case_data;d.folder('层级A');folder_ui.reload();folder_ui.enter('层级A')
    expect(folder_ui.win.get_by_role('button',name='返回',exact=True)).to_be_enabled()
    folder_ui.win.get_by_role('button',name='返回',exact=True).click()
    expect(folder_ui.card('层级A')).to_be_visible()
    folder_ui.win.get_by_role('button',name='前进',exact=True).click()
    expect(folder_ui.win.get_by_role('navigation',name='空间路径').get_by_text('层级A',exact=True)).to_be_visible()

@pytest.mark.case('FOLDER-002')
def test_create_folder_ui_current_directory(case_data,folder_ui):
    ui=folder_ui;p=ui.page
    ui.win.get_by_role('main').click(button='right',position={'x':8,'y':8})
    p.get_by_role('menuitem',name='新建文件夹',exact=True).click()
    dialog=p.get_by_role('dialog').last
    expect(dialog).to_be_visible();dialog.get_by_role('textbox').fill('界面新建目录')
    started=time.monotonic()
    try:
        with p.expect_response(lambda r:r.url.split('?')[0].endswith('/api/v1/spaces') and r.request.method=='POST',timeout=30000) as pending:
            dialog.get_by_role('button',name=re.compile(r'确\s*定|创\s*建')).click()
        response=pending.value
        case_data.note('ui_folder_create_response',http_status=response.status,elapsed_seconds=round(time.monotonic()-started,2),
                       request=response.request.post_data_json)
        created=require_success(result(response),'UI create folder')
        case_data.note('ui_folder_created',space_id=str(created['id']))
        expect(dialog).not_to_be_visible(timeout=15000)
        expect(ui.card('界面新建目录')).to_be_visible(timeout=30000)
    except Exception as error:
        case_data.note('ui_folder_create_failed',error_type=type(error).__name__,elapsed_seconds=round(time.monotonic()-started,2))
        raise
    found=next(x for x in case_data.api.folders(case_data.root) if x['name']=='界面新建目录')
    assert str(found['parent_id'])==case_data.root

@pytest.mark.case('FOLDER-003')
def test_folder_names_duplicate_and_persistence(case_data,folder_ui):
    d=case_data;a=d.folder('中文边界目录')
    assert not d.api.call('POST','/spaces',{'name':'中文边界目录','parent_id':d.root}).ok,'Duplicate folder accepted'
    assert not d.api.call('POST','/spaces',{'name':'','parent_id':d.root}).ok,'Empty folder accepted'
    d.api.ok('PUT',f"/spaces/{a['id']}",{'name':'重命名目录'})
    folder_ui.reload();expect(folder_ui.card('重命名目录')).to_be_visible()
    assert d.api.ok('GET',f"/spaces/{a['id']}")['name']=='重命名目录'

@pytest.mark.case('FOLDER-005')
def test_import_multifile_chinese_and_zero_byte(case_data,folder_ui):
    d=case_data;ui=folder_ui
    ui.win.get_by_role('main').click(button='right',position={'x':8,'y':8})
    with ui.page.expect_file_chooser() as chooser:ui.page.get_by_role('menuitem',name='导入文件',exact=True).click()
    chooser.value.set_files([{'name':'导入中文.md','mimeType':'text/markdown','buffer':'# 标题\n确切的文件内容'.encode()},{'name':'sample.csv','mimeType':'text/csv','buffer':b'name,value\ntest,42'},{'name':'empty.txt','mimeType':'text/plain','buffer':b''}])
    expect(ui.card('导入中文.md')).to_be_visible(timeout=30000);expect(ui.card('sample.csv')).to_be_visible()
    fs=d.api.files(d.root);d.productions.extend(pid(f) for f in fs)
    assert 'empty.txt' not in [f['file_name'] for f in fs],'Zero byte upload created a production'
    f=next(f for f in fs if f['file_name']=='导入中文.md')
    assert '确切的文件内容' in json.dumps(d.api.read(pid(f)),ensure_ascii=False)

@pytest.mark.case('FOLDER-006')
def test_upload_conflicts_keep_both_replace(case_data,folder_ui):
    d=case_data;original=d.upload('conflict.md',b'original')
    conflicts=d.api.ok('POST','/productions/name-conflicts',{'space_id':d.root,'file_names':['conflict.md']})
    assert conflicts['conflicts'];both=d.upload('conflict.md',b'second',strategy='keep_both')
    assert len(set(file_names(d)))==2
    latest=d.upload('conflict.md',b'replacement',strategy='replace')
    assert pid(latest)!=pid(original)
    assert any(str(t['id'])==pid(original) for t in d.api.trash()),'Replaced file missing from trash'
    assert 'replacement' in json.dumps(d.api.read(pid(latest)))
    folder_ui.reload();expect(folder_ui.card('conflict.md')).to_be_visible()

@pytest.mark.case('FOLDER-008')
def test_file_rename_id_and_content(case_data,folder_ui):
    d=case_data;a=d.upload('before.md',b'rename immutable bytes')
    d.api.ok('PATCH',f'/productions/{pid(a)}',{'file_name':'重命名.txt'})
    f=d.api.ok('GET',f'/productions/{pid(a)}');assert str(f['production_id'])==pid(a);assert f['file_name']=='重命名.txt'
    assert 'rename immutable bytes' in json.dumps(d.api.read(pid(a)))
    folder_ui.reload();expect(folder_ui.card('重命名.txt')).to_be_visible()

@pytest.mark.case('FOLDER-009')
def test_recursive_folder_and_file_copy(case_data,folder_ui):
    d=case_data;a=d.folder('源');child=d.folder('子',a['id']);d.upload('内容.md',b'copy deeply',child['id']);target=d.folder('目标')
    d.api.ok('POST','/productions/copy',{'production_ids':[],'space_ids':[str(a['id'])],'target_space_id':str(target['id'])})
    copied=d.api.folders(target['id']);assert len(copied)==1;assert str(copied[0]['id'])!=str(a['id'])
    sub=d.api.folders(copied[0]['id']);fs=d.api.files(sub[0]['id']);assert len(fs)==1;assert 'copy deeply' in json.dumps(d.api.read(pid(fs[0])))
    folder_ui.reload();expect(folder_ui.card('源')).to_be_visible();expect(folder_ui.card('目标')).to_be_visible()

@pytest.mark.case('FOLDER-010')
def test_move_preserves_identity_and_bytes(case_data,folder_ui):
    d=case_data;a=d.upload();target=d.folder('移动目标')
    d.prepare_unsynced([a])
    d.api.ok('POST','/productions/move',{'production_ids':[pid(a)],'space_ids':[],'target_space_id':str(target['id'])})
    assert not d.api.files(d.root);fs=d.api.files(target['id']);assert pid(fs[0])==pid(a)
    assert d.name in json.dumps(d.api.read(pid(a)),ensure_ascii=False)
    folder_ui.reload();folder_ui.enter('移动目标');expect(folder_ui.card('说明.md')).to_be_visible()

@pytest.mark.case('FOLDER-011')
@pytest.mark.parametrize('descendant',[False,True],ids=['self','descendant'])
def test_move_rejects_self_and_descendant(case_data,descendant):
    d=case_data;a=d.folder('父');target=d.folder('子',a['id']) if descendant else a
    r=d.api.call('POST','/productions/move',{'production_ids':[],'space_ids':[str(a['id'])],'target_space_id':str(target['id'])})
    require_denied(r);assert str(d.api.ok('GET',f"/spaces/{a['id']}")['parent_id'])==d.root

@pytest.mark.case('FOLDER-012')
def test_batch_move_and_delete_selected_only(case_data,folder_ui):
    d=case_data;a=d.upload('a.md');b=d.upload('b.md');d.upload('留存.md');target=d.folder('批量目标')
    d.prepare_unsynced([a,b])
    d.api.ok('POST','/productions/move',{'production_ids':[pid(a),pid(b)],'space_ids':[],'target_space_id':str(target['id'])})
    assert file_names(d)==['留存.md'];assert len(d.api.files(target['id']))==2
    d.api.ok('POST','/spaces/batch-delete',{'items':[{'item_type':'production','item_id':pid(a)},{'item_type':'production','item_id':pid(b)}]})
    assert not d.api.files(target['id']);assert file_names(d)==['留存.md']
    folder_ui.reload();expect(folder_ui.card('留存.md')).to_be_visible()

@pytest.mark.case('FOLDER-016')
def test_tags_normalize_deduplicate_remove(case_data,folder_ui):
    d=case_data;a=d.upload();tags=d.api.ok('POST',f'/tag-bindings/production/{pid(a)}',{'tag_names':['RegressionTag','regressiontag']})
    assert len(tags)==1;assert tags[0]['tag_name']=='regressiontag'
    d.api.ok('DELETE',f"/tag-bindings/production/{pid(a)}/{tags[0]['tag_id']}")
    folder_ui.reload();folder_ui.menu('说明.md','显示简介')
    expect(folder_ui.page.locator('.ds-window[data-app-id="property"]')).to_be_visible()

@pytest.mark.case('FOLDER-017')
def test_search_name_views_and_reload(case_data,folder_ui):
    d=case_data;d.upload('needle独有.md');d.upload('其它.md');ui=folder_ui;ui.reload()
    search=ui.win.get_by_role('textbox',name='搜索空间内容');search.fill('needle独有')
    expect(ui.card('needle独有.md')).to_be_visible();expect(ui.card('其它.md')).to_have_count(0)
    search.fill('');expect(ui.card('其它.md')).to_be_visible()
    radios=ui.win.get_by_role('radiogroup',name='视图模式').get_by_role('radio');radios.nth(1).locator('..').click();expect(radios.nth(1)).to_be_checked();radios.nth(0).locator('..').click();expect(ui.card('needle独有.md')).to_be_visible()

@pytest.mark.case('FOLDER-018')
def test_delete_restore_content_and_name_conflict(case_data,folder_ui):
    d=case_data;a=d.upload('restore.md',b'restore original');d.api.delete_file(pid(a));assert not d.api.files(d.root)
    d.upload('restore.md',b'new occupant');d.api.ok('POST',f'/productions/{pid(a)}/restore')
    names=file_names(d);assert len(names)==2 and len(set(names))==2
    assert 'restore original' in json.dumps(d.api.read(pid(a)))
    folder_ui.reload();expect(folder_ui.card('restore.md')).to_be_visible()

@pytest.mark.case('FOLDER-019')
def test_purge_owned_file_and_folder(case_data):
    d=case_data;a=d.upload('purge.md');s=d.folder('待永久删除');d.api.delete_file(pid(a));d.api.ok('DELETE',f"/spaces/{s['id']}")
    d.api.ok('DELETE',f'/productions/{pid(a)}/purge');d.api.ok('DELETE',f"/spaces/{s['id']}/purge")
    assert not any(str(t['id']) in (pid(a),str(s['id'])) for t in d.api.trash())
    assert not d.api.call('GET',f'/productions/{pid(a)}').ok
    d.productions.remove(pid(a));d.spaces.remove(str(s['id']))
