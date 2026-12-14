import json
import pytest
from playwright.sync_api import expect
from support.auth_api import require_denied
from tests.folder.test_folder_core import pid
pytestmark=[pytest.mark.folder,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

def grant(d,path,uid,perm='r'):
    d.api.ok('PUT',path+'/whitelist',{'subject_type':'user','subject_id':uid,'perm_mask':perm})
def denied(r,purpose):
    try:require_denied(r)
    except AssertionError:raise AssertionError(f'[PRODUCT] {purpose}: HTTP={r.status}, code={r.code}') from None

@pytest.mark.case('FOLDER-020')
@pytest.mark.requires_members(2)
@pytest.mark.parametrize('permission',['r','rw','rwx'])
@pytest.mark.parametrize('target',['folder','file'])
def test_receiver_real_permission_matrix(case_data,folder_ui,other_api,folder_session,permission,target):
    d=case_data;other,account=other_api;f=d.upload('shared.md',b'permission sample')
    uid=account.user_id;owner=folder_session['account'].user_id
    path=f'/spaces/{d.root}' if target=='folder' else f'/resources/production/{pid(f)}'
    grant(d,path,uid,permission)
    assert 'permission sample' in json.dumps(other.read(pid(f)))
    change=other.call('PATCH',f'/productions/{pid(f)}',{'file_name':'receiver.md'})
    if permission=='r':denied(change,'Read-only receiver changed file')
    else:assert change.ok,'[PRODUCT] Write receiver cannot rename shared file'
    share=other.call('PUT',path+'/whitelist',{'subject_type':'user','subject_id':owner,'perm_mask':'r'})
    if permission=='rwx':assert share.ok,'[PRODUCT] Manager cannot share resource'
    else:denied(share,'Receiver without management permission re-shared resource')
    if target=='folder':
        create=other.call('POST','/spaces',{'name':'接收方新目录','parent_id':d.root})
        if create.ok:
            sid=str(create.data['id']);d.spaces.append(sid);d.persist()
        if permission=='r':denied(create,'Read-only receiver created child')
        else:assert create.ok,'[PRODUCT] Writable receiver cannot create child folder'
        rename=other.call('PUT',f'/spaces/{d.root}',{'name':d.name+'R'})
        if permission=='rwx':assert rename.ok,'[PRODUCT] Manager cannot rename folder'
        else:denied(rename,'Receiver without management permission renamed folder')
    d.note('permission_matrix',target=target,permission=permission,read=True,rename_file=change.ok,reshare=share.ok)
    folder_ui.reload()
    # Successful list responses can precede the rendered card; use the folder readiness budget.
    expect(folder_ui.card('shared.md' if permission=='r' else 'receiver.md'),
           '[UI] Shared file did not render after permission checks and refresh').to_be_visible(timeout=30000)

@pytest.mark.case('FOLDER-022')
@pytest.mark.requires_members(2)
def test_inheritance_blacklist_revocation_independent_file(case_data,folder_ui,other_api):
    d=case_data;other,account=other_api;uid=account.user_id
    a=d.upload('inherit.md');b=d.upload('independent.md');grant(d,f'/spaces/{d.root}',uid)
    other.read(pid(a));other.read(pid(b))
    path=f'/resources/production/{pid(a)}'
    d.api.ok('PUT',path+'/blacklist',{'subject_type':'user','subject_id':uid})
    denied(other.call('POST','/files/read',{'production_id':pid(a)}),'Blacklisted file remains readable')
    assert pid(a) not in [str(f['production_id']) for f in other.files(d.root)],'[PRODUCT] Blacklisted file appears in inherited listing'
    d.api.ok('DELETE',path+f'/blacklist/user/{uid}');other.read(pid(a))
    grant(d,f'/resources/production/{pid(b)}',uid)
    d.api.ok('DELETE',f'/spaces/{d.root}/whitelist/user/{uid}')
    denied(other.call('POST','/files/read',{'production_id':pid(a)}),'Revoked inherited file remains readable')
    other.read(pid(b));d.note('inheritance_blacklist_revocation',verified=True)
    folder_ui.reload();expect(folder_ui.card('independent.md')).to_be_visible()

@pytest.mark.case('FOLDER-023')
@pytest.mark.requires_members(2)
def test_shared_deletion_in_deleters_trash_and_restore(case_data,folder_ui,other_api):
    d=case_data;other,account=other_api;f=d.upload('receiver-delete.md',b'shared deletion content')
    grant(d,f'/spaces/{d.root}',account.user_id,'rw')
    other.delete_file(pid(f))
    receiver_trash=other.trash();owner_trash=d.api.trash()
    d.note('shared_delete_trash',production_id=pid(f),receiver_entries=[t for t in receiver_trash if str(t['id'])==pid(f)],
           owner_entries=[t for t in owner_trash if str(t['id'])==pid(f)])
    assert any(str(t['id'])==pid(f) for t in receiver_trash),'[PRODUCT] Deleted shared file absent from deleter trash'
    assert not any(str(t['id'])==pid(f) for t in owner_trash),'[PRODUCT] Shared deletion entered original owner trash'
    other.ok('POST',f'/productions/{pid(f)}/restore')
    assert 'shared deletion content' in json.dumps(d.api.read(pid(f)))
    folder_ui.reload();expect(folder_ui.card('receiver-delete.md')).to_be_visible()

@pytest.mark.case('FOLDER-024')
@pytest.mark.requires_members(2)
def test_transfer_folder_to_dedicated_receiver(case_data,folder_ui,other_api):
    d=case_data;other,account=other_api;folder=d.folder('移交目录');sid=str(folder['id'])
    result=d.api.ok('POST',f'/spaces/{sid}/transfer',{'new_owner_id':account.user_id})
    d.owners[sid]=other;d.note('ownership_transferred',space_id=sid,response=result)
    detail=other.ok('GET',f'/spaces/{sid}')
    assert str(detail['owner_id'])==account.user_id,'[PRODUCT] Transfer owner mismatch'
    assert str(detail['parent_id'])!=d.root,'[PRODUCT] Transferred folder still under inaccessible original parent'
    denied(d.api.call('GET',f'/spaces/{sid}'),'Original owner retains transferred folder access')
    folder_ui.reload();expect(folder_ui.card('移交目录')).to_have_count(0)
