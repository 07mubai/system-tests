import hashlib
import pytest
from playwright.sync_api import expect
from support.auth_api import result,require_success
pytestmark=[pytest.mark.folder,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

@pytest.mark.case('FOLDER-007')
def test_real_multipart_status_complete_download_hash(case_data,folder_ui):
    d=case_data;api=d.api;request=api.rt.api.request
    base=api.rt.settings.base_url+'/api/v1';headers={'Authorization':'Bearer '+api.token}
    content=(b'Zleap multipart real roundtrip.\n' * 400000)[:10*1024*1024+123]
    init=require_success(result(request.post(base+'/productions/multipart/init',headers=headers,form={'space_id':d.root,'file_name':'multipart.bin','total_size':str(len(content)),'chunk_size':str(5*1024*1024)})),'multipart init')
    uid=init['upload_id'];complete=False;d.note('multipart_started',upload_id=uid,bytes=len(content),chunks=init['chunks'])
    try:
        size=int(init['chunk_size'])
        for index,start in enumerate(range(0,len(content),size),1):
            require_success(result(request.post(base+f'/productions/multipart/{uid}/upload',headers=headers,multipart={'part_number':str(index),'file':{'name':f'part{index}','mimeType':'application/octet-stream','buffer':content[start:start+size]}},timeout=90000)),'upload chunk')
            status=api.ok('GET',f'/productions/multipart/{uid}/status');d.note('multipart_status',status=status)
            assert index in status['parts'],'Uploaded part absent from resume status'
        obj=api.ok('POST',f'/productions/multipart/{uid}/complete',{})
        d.productions.append(str(obj['production_id']));d.persist();complete=True
        f=api.ok('GET',f"/productions/{obj['production_id']}")
        downloaded=api.download(f)
        assert len(downloaded)==len(content) and hashlib.sha256(downloaded).digest()==hashlib.sha256(content).digest(),'[PRODUCT] Multipart downloaded bytes differ'
        d.note('multipart_hash_verified',sha256=hashlib.sha256(content).hexdigest(),bytes=len(content))
        folder_ui.reload();expect(folder_ui.card('multipart.bin')).to_be_visible()
    finally:
        if not complete:api.ok('POST',f'/productions/multipart/{uid}/abort')
