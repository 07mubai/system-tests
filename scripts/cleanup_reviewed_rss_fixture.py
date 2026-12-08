"""Dispose the single RSS fixture retained by an overly strict summary-prefix assertion."""
import json
import sys
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playwright.sync_api import sync_playwright
from support.settings import Settings
from support.runtime import Runtime
from support.folder import FolderAPI,CaseData

class Config:
    def getoption(self,key):
        return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(key)

def main():
    original=ROOT/'runs/FOLDER-20261118-full1/tests_folder_test_folder_rss.py__test_rss_ui_collect_real_articles_and_read_outputs_chromium_/data.json'
    source=json.loads(original.read_text(encoding='utf-8'))
    rerun=json.loads((ROOT/'runs/FOLDER-20261118-rss-bodyfix/results.json').read_text(encoding='utf-8'))
    assert rerun['counts']=={'passed':1,'failed':0,'blocked':0,'skipped':0}
    assert source['root_id']=='13636' and set(source['production_ids'])=={'2696','2697'}
    assert source['connector_ids']==['101'] and source['task_ids']==['5084']
    output=ROOT/'runs'/('FOLDER-rss-disposition-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    output.mkdir()
    settings=Settings(Config())
    state={'source_ledger':str(original.relative_to(ROOT)),'original_ledger_modified':False,
           'reason':'Publisher lead-in differs from extracted body; substantial body fragment comparison passed in rss-bodyfix',
           'root_id':'13636','production_ids':['2696','2697'],'connector_ids':['101'],'task_ids':['5084'],'status':'preflight'}
    with sync_playwright() as p:
        request=p.request.new_context();rt=Runtime(settings,request)
        try:
            rt.prepare_account(settings.accounts[0]);api=FolderAPI(rt,rt.sessions[-1]['access_token'])
            root=api.ok('GET','/spaces/13636')
            assert root['name']==source['root_name'] and root['name'].startswith('QA1118')
            cfg=api.ok('GET','/connector-configs/101')
            assert str(cfg['output_space_id'])=='13636'
            assert str(cfg['task_id'])=='5084'
            for pid in source['production_ids']:
                assert str(api.ok('GET','/productions/'+pid)['space_id'])=='13636'
            data=CaseData(api,'13636',source['root_name'],output)
            data.productions=source['production_ids'];data.connectors=source['connector_ids'];data.tasks=source['task_ids']
            data.cleanup(False)
            for path in ('/spaces/13636','/productions/2696','/productions/2697','/connector-configs/101','/tasks/5084'):
                check=api.call('GET',path)
                assert not check.ok and check.code in (40400,40401),f'Resource remains: {path}: {check}'
            state['status']='deleted_purged_and_read_verified'
        except Exception as exc:
            state['status']='cleanup_failed';state['error']=str(exc)
            raise
        finally:
            state['session_cleanup']=rt.cleanup_since(0);state['cleanup_records']=rt.cleanup
            (output/'disposition.json').write_text(settings.redactor.clean(json.dumps(state,ensure_ascii=False,indent=2)),encoding='utf-8')
            request.dispose()
    print('DISPOSITION:',output,state['status'])
    return 1 if state['session_cleanup'] else 0

if __name__=='__main__':
    raise SystemExit(main())
