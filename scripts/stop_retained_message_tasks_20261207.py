"""Cancel only active instances of tasks retained by this migration's failed setup runs."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playwright.sync_api import sync_playwright
from support.settings import Settings
from support.runtime import Runtime
from support.message import MessageAPI,rows
from support.auth_api import require_success
class Config:
    def getoption(self,key):
        return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(key)
def main():
    settings=Settings(Config());records=[]
    for suffix in ('AUTO1','AUTO3','AUTO4'):
        directory=ROOT/'runs'/('MESSAGE-MIGRATION-20261207-'+suffix)
        for source in directory.glob('tests_*/data.json'):
            data=json.loads(source.read_text(encoding='utf-8'))
            assert data['retained'] and data['root_name'].startswith('QAM039')
            records.append((source,data))
    with sync_playwright() as pw:
        request=pw.request.new_context();rt=Runtime(settings,request)
        try:
            account=rt.prepare_account(settings.folder_account(0))
            if not rt.sessions:
                rt.remember(require_success(rt.api.call('POST','/auth/login/contact',body={'contact':account.contact,'password':account.password}),'retained task login'))
            api=MessageAPI(rt,rt.sessions[-1]['access_token'])
            for source,data in records:
                evidence=[]
                for tid in data['task_ids']:
                    task=api.ok('GET',f'/tasks/{tid}')
                    assert str(task['target_space_id'])==str(data['root_id']) and data['root_name'] in task['task_name'],'Ownership mismatch; no mutation'
                    if task['entity_status']!='disabled':
                        api.ok('POST',f'/tasks/{tid}/disable',{'disabled':True})
                    before=rows(api.ok('GET',f'/tasks/{tid}/instances'))
                    for instance in before:
                        if instance.get('status') in ('created','queued','assigned','running'):
                            iid=str(instance.get('instance_id') or instance.get('id'))
                            api.ok('POST',f'/tasks/{tid}/cancel',{'instance_id':iid})
                    after=rows(api.ok('GET',f'/tasks/{tid}/instances'))
                    assert not any(x.get('status') in ('created','queued','assigned','running') for x in after),'Retained task still active'
                    assert api.ok('GET',f'/tasks/{tid}')['entity_status']=='disabled'
                    evidence.append({'task_id':tid,'before':before,'after':after,'task_retained':True,'plan_disabled':True})
                source.with_name('retained-task-stop.json').write_text(settings.redactor.clean(json.dumps(evidence,ensure_ascii=False,indent=2)),encoding='utf-8')
                print(source.parent.name+': retained tasks disabled and active instances cancelled')
        finally:
            problems=rt.cleanup_since(0)
            request.dispose()
            if problems:raise RuntimeError('Task stop session cleanup requires review')
if __name__=='__main__':main()
