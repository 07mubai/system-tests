"""ID-scoped disposal of reviewed group/local automation-driver failures.

Original evidence stays intact. Product-failure fixtures are outside this manifest.
"""
import argparse,json,sys
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playwright.sync_api import sync_playwright
from support.settings import Settings
from support.runtime import Runtime
from support.folder import FolderAPI,CaseData
class Config:
    def getoption(self,key):return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(key)
RUNS=['FOLDER-20261118-groups-local1','FOLDER-20261119-groups-local2','FOLDER-20261119-groups3','FOLDER-20261119-groups4']
# Registered conversation-space associations missing from older ledger versions.
MAPPINGS={'2013':'13649','2015':'13652','2016':'13657'}
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    output=ROOT/'runs'/('FOLDER-group-disposition-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'));output.mkdir()
    state={'environment':'https://os-beta.zleap.com','mode':'apply' if args.apply else 'read_only',
           'reason':'Reviewed locator/driver failures; no product-failure fixtures included',
           'original_ledgers_modified':False,'cases':[],'orphan_groups':[],'session_cleanup':[]}
    settings=Settings(Config())
    def save():
        (output/'disposition.json').write_text(settings.redactor.clean(json.dumps(state,ensure_ascii=False,indent=2)),encoding='utf8')
    sources=[]
    for run in RUNS:
        sources+=list((ROOT/'runs'/run).glob('*/data.json'))
    sources += [ROOT/'runs/group-flow-inspect/data.json',ROOT/'runs/group-flow-inspect-next/data.json']
    assert len(sources)==12,'Reviewed ledger count differs; inspect before cleanup'
    with sync_playwright() as pw:
        req=pw.request.new_context();rt=Runtime(settings,req)
        try:
            owner=rt.prepare_account(settings.folder_account(0));api=FolderAPI(rt,rt.sessions[-1]['access_token'])
            groups=api.ok('GET','/groups?mine_only=true');groups=groups.get('list',[]) if isinstance(groups,dict) else groups
            byid={str(g['id']):g for g in groups};plans=[]
            # Check all records before performing the first mutation.
            for source in sources:
                obj=json.loads(source.read_text(encoding='utf8'));assert obj['root_name'].startswith('QA')
                assert not obj.get('task_ids') and not obj.get('connector_ids'),'Async fixture outside this reviewed scope'
                spaces=list(map(str,obj['space_ids']));gids=list(map(str,obj.get('group_ids',[])))
                mapping={**MAPPINGS,**obj.get('conversation_spaces',{})}
                for sid in spaces:
                    live=api.call('GET',f'/spaces/{sid}')
                    if not live.ok:
                        assert live.code in (40400,40401),f'Unexpected space response {sid}: {live.code}'
                        continue
                    row=live.data;assert str(row['owner_id'])==owner.user_id,f'Space owner changed {sid}'
                    if sid==str(obj['root_id']):assert row['name']==obj['root_name'],f'Root name changed {sid}'
                    else:assert str(row.get('parent_id')) in spaces or str(row.get('group_id')) in gids,f'Space not within fixture {sid}'
                for gid in gids:
                    row=byid.get(gid)
                    if row:assert str(row['owner_id'])==owner.user_id and 'QA' in row['name'],f'Group differs from fixture {gid}'
                for fid in obj['production_ids']:
                    live=api.call('GET',f'/productions/{fid}')
                    if live.ok:assert str(live.data['space_id']) in spaces,f'File moved outside fixture {fid}'
                    else:assert live.code in (40400,40401)
                plans.append((source,obj,mapping))
            # Group 2001 is registered in the prior independent residual cleanup evidence.
            evidence=json.loads((ROOT/'runs/group-root-diagnostic/residual-cleanup.json').read_text(encoding='utf8'))
            assert any(x.get('group_id')=='2001' and x.get('delete_code')==40300 for x in evidence)
            orphan=byid.get('2001')
            if orphan:assert str(orphan['owner_id'])==owner.user_id and 'QA' in orphan['name']
            for index,(source,obj,mapping) in enumerate(plans):
                record={'source':str(source.relative_to(ROOT)),'root_id':obj['root_id'],'status':'reviewed'};state['cases'].append(record);save()
                if not args.apply:continue
                directory=output/str(index);directory.mkdir();d=CaseData(api,obj['root_id'],obj['root_name'],directory)
                for attr,key in [('spaces','space_ids'),('productions','production_ids'),('projects','project_ids'),('conversations','conversation_ids'),('groups','group_ids')]:
                    setattr(d,attr,list(map(str,obj.get(key,[]))))
                # Projects removed in the earlier inspection are already absent; don't re-delete.
                d.projects=[x for x in d.projects if api.call('GET',f'/projects/{x}').ok]
                d.groups=[x for x in d.groups if x in byid]
                d.conversation_spaces={cid:mapping[cid] for cid in d.conversations if cid in mapping}
                # Already purged conversation spaces mean disband was completed previously.
                d.conversations=[cid for cid in d.conversations if cid not in d.conversation_spaces or api.call('GET',f'/spaces/{d.conversation_spaces[cid]}').ok]
                rt.case='reviewed_disposition:'+obj['root_id']
                try:
                    d.cleanup(False)
                    for sid in d.spaces:
                        check=api.call('GET',f'/spaces/{sid}');assert check.code in (40400,40401),f'Space remains {sid}'
                    for fid in d.productions:
                        check=api.call('GET',f'/productions/{fid}');assert check.code in (40400,40401),f'File remains {fid}'
                    record['status']='deleted_and_verified'
                except Exception as exc:
                    record.update(status='cleanup_failed',error=settings.redactor.clean(str(exc)));raise
                finally:save()
            if orphan:
                row={'group_id':'2001','source':'group-root-diagnostic/residual-cleanup.json','status':'reviewed'};state['orphan_groups'].append(row)
                if args.apply:
                    api.delete_owned_group('2001');row['status']='deleted_and_verified'
            save()
        finally:
            state['session_cleanup_issues']=rt.cleanup_since(0);state['session_cleanup']=rt.cleanup
            state['permission_cleanup_events']=[x for x in rt.events if x['kind']=='permission_account_cleanup'];save();req.dispose()
    print(output);print([(r['root_id'],r['status']) for r in state['cases']])
if __name__=='__main__':main()
