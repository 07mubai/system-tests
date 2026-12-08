"""Recover only the uniquely named Agent created during the ENTRY2 timeout; retain it."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playwright.sync_api import sync_playwright
from support.settings import Settings
from support.runtime import Runtime
from support.message import MessageAPI, rows
from support.auth_api import require_success
class Config:
    def getoption(self,key):
        return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(key)
def main():
    source=ROOT/'runs/MESSAGE-MIGRATION-20261207-ENTRY2/tests_message_test_agent.py__test_conversation_skill_assembly_persist_new_topic_remove_chromium_/data.json'
    data=json.loads(source.read_text(encoding='utf-8'))
    assert data['retained'] and data['root_name']=='QAM038e9d3abcf4'
    settings=Settings(Config())
    with sync_playwright() as pw:
        request=pw.request.new_context();rt=Runtime(settings,request)
        try:
            account=rt.prepare_account(settings.folder_account(0))
            if not rt.sessions:
                auth=require_success(rt.api.call('POST','/auth/login/contact',body={'contact':account.contact,'password':account.password}),'retention lookup login')
                rt.remember(auth)
            api=MessageAPI(rt,rt.sessions[-1]['access_token'])
            matches=[x for x in rows(api.ok('GET','/agents')) if x.get('agent_name')=='QAd59d886616b4']
            assert len(matches)==1,'Unique retained Agent was not found; no ledger change'
            agent=matches[0];aid=str(agent['id']);sid=str(agent['home_space_id'])
            backup=source.with_name('data-before-agent-recovery.json')
            if not backup.exists():backup.write_text(source.read_text(encoding='utf-8'),encoding='utf-8')
            for key,value in [('agent_ids',aid),('space_ids',sid),('managed_space_ids',sid)]:
                if value not in data[key]:data[key].append(value)
            note={'kind':'agent_committed_after_click_timeout_recovered','agent_id':aid,'home_space_id':sid,'retained':True,'remote_deleted':False}
            if note not in data['notes']:data['notes'].append(note)
            source.write_text(settings.redactor.clean(json.dumps(data,ensure_ascii=False,indent=2)),encoding='utf-8')
            source.with_name('retention-recovery.json').write_text(json.dumps(note,ensure_ascii=False,indent=2),encoding='utf-8')
            print('Retained Agent ledger recovered:',aid)
        finally:
            problems=rt.cleanup_since(0)
            request.dispose()
            if problems:raise RuntimeError('Retention lookup session cleanup requires review')
if __name__=='__main__':main()
