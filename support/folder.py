"""Real Files API helpers; writes are confined to a per-case owned root."""
import hashlib, json, mimetypes, re, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import expect
from support.auth_api import result, require_success
from support.onboarding import install_tour_skipper

class FolderAPI:
    def __init__(self, runtime, token):
        self.rt,self.token=runtime,token
    def call(self,method,path,body=None):
        return self.rt.api.call(method,path,self.token,body)
    def ok(self,method,path,body=None):
        return require_success(self.call(method,path,body), method+' '+path)
    def delete_owned_group(self, gid):
        """Only call for a group ID registered as created by this case."""
        response=self.call('DELETE',f'/groups/{gid}')
        if response.code==40300:
            elevated=getattr(self.rt,'group_cleanup_api',None)
            if elevated is None:
                account=self.rt.settings.permission_cleanup_account()
                self.rt.prepare_account(account)
                elevated=FolderAPI(self.rt,self.rt.sessions[-1]['access_token'])
                self.rt.group_cleanup_api=elevated
            self.rt.event('permission_account_cleanup',resource='owned_test_group',group_id=str(gid),
                          account='permissions-admin',reason='Ordinary owner denied by organization app write permission; cleanup only')
            response=elevated.call('DELETE',f'/groups/{gid}')
        if not response.ok and response.code not in (40400,40401):
            raise AssertionError(f'delete group {gid}: {response.code}')
        groups=self.ok('GET','/groups?mine_only=true&page=1&page_size=100')
        groups=groups.get('list',[]) if isinstance(groups,dict) else groups
        assert not any(str(row['id'])==str(gid) for row in groups),f'Group remains after cleanup: {gid}'
        return response
    def upload(self,space,name,content=b'Folder automated regression content',strategy=None):
        fields={'space_id':str(space),'file':{'name':name,'mimeType':mimetypes.guess_type(name)[0] or 'application/octet-stream','buffer':content}}
        if strategy:fields['on_conflict']=strategy
        response=self.rt.api.request.post(self.rt.settings.base_url+'/api/v1/productions/upload',headers={'Authorization':'Bearer '+self.token},multipart=fields,timeout=90000)
        return require_success(result(response),'upload '+name)
    def files(self,space):
        d=self.ok('GET',f'/productions?space_id={space}&page=1&page_size=100&include_content_metadata=true')
        return d.get('list',[]) if isinstance(d,dict) else d
    def folders(self,space):
        d=self.ok('GET',f'/spaces?parent_id={space}&limit=100')
        return d.get('list',[]) if isinstance(d,dict) else d
    def read(self,pid):return self.ok('POST','/files/read',{'production_id':str(pid)})
    def download(self,file):
        space=file['space_id'];key=file['object_key']
        r=self.rt.api.request.get(self.rt.settings.base_url+f'/api/v1/spaces/{space}/objects/{key}/download',headers={'Authorization':'Bearer '+self.token},timeout=90000)
        assert r.ok, f'Download HTTP {r.status}'
        return r.body()
    def delete_file(self,pid):return self.ok('POST','/spaces/batch-delete',{'items':[{'item_type':'production','item_id':str(pid)}]})
    def trash(self):return self.ok('GET','/trash?page=1&page_size=100').get('list',[])

class FolderPage:
    def __init__(self,page,on_tour_skipped=None):
        self.page=page
        self.current_space_id=None
        install_tour_skipper(page,on_tour_skipped)
    @property
    def win(self):return self.page.locator('.ds-window[data-app-id="space"]').last
    @property
    def search_box(self):
        return self.win.get_by_role('textbox',name=re.compile(r'^搜索(?:文件|空间)内容$'))
    def card(self,name):return self.win.get_by_role('main').get_by_role('button').filter(has=self.page.get_by_title(name,exact=True)).first
    def enter(self,name):
        card=self.card(name)
        space_id=card.get_attribute('data-space-id',timeout=30000)
        card.dblclick(timeout=30000)
        expect(self.win.get_by_role('navigation',name='空间路径').get_by_text(name,exact=True)).to_be_visible(timeout=30000)
        self.current_space_id=space_id
    def menu(self,name,action):
        self.card(name).click(button='right')
        self.page.get_by_role('menuitem',name=action,exact=True).click()
    def reload(self):
        # Refresh invalidates both directory and file queries; its toast fires before either finishes.
        def listing(response, endpoint, field):
            parsed=urlsplit(response.url)
            if response.request.method != 'GET' or parsed.path != '/api/v1/'+endpoint:
                return False
            return self.current_space_id is None or parse_qs(parsed.query).get(field)==[str(self.current_space_id)]
        self.win.get_by_role('main').click(button='right',position={'x':8,'y':8},timeout=30000)
        with self.page.expect_response(lambda r: listing(r,'productions','space_id'),timeout=30000) as files, \
             self.page.expect_response(lambda r: listing(r,'spaces','parent_id'),timeout=30000) as spaces:
            self.page.get_by_role('menuitem',name='重新载入',exact=True).click(timeout=30000)
        for pending in (files,spaces):
            response=pending.value
            response.finished()
            require_success(result(response),'UI folder refresh')
        expect(self.win.get_by_role('main').locator('.ant-skeleton')).to_have_count(0,timeout=30000)
    def screenshot(self,path):
        self.win.screenshot(path=str(path),mask=[self.win.locator('input,textarea')])

class CaseData:
    def __init__(self,api,root,name,artifact_dir):
        self.api,self.root,self.name,self.artifact_dir=api,str(root),name,artifact_dir
        self.managed_space_ids=set();self.projects=[];self.conversations=[];self.groups=[];self.disbanded_spaces=[];self.conversation_spaces={};self.spaces=[str(root)];self.productions=[];self.connectors=[];self.tasks=[];self.owners={};self.retained=False;self.notes=[]
    def folder(self,name,parent=None):
        d=self.api.ok('POST','/spaces',{'name':name,'parent_id':str(parent or self.root)})
        self.spaces.append(str(d['id']));self.persist();return d
    def upload(self,name='说明.md',content=None,space=None,strategy=None):
        data=self.api.upload(space or self.root,name,content if content is not None else ('# 系统回归\n测试标记：'+self.name+'\n验证创建、读取、复制、移动、删除和恢复。').encode(),strategy)
        self.productions.append(str(data['production_id']));self.persist();return data
    def prepare_unsynced(self, files):
        """Cancel automatic ingestion only for files created by this case."""
        for file in files:
            production_id = str(file['production_id'])
            assert production_id in self.productions, '[PRECONDITION] Sync reset requires an owned test file'
            row = next(x for x in self.api.files(file['space_id'])
                       if str(x['production_id']) == production_id)
            if row.get('sync_to_knowledge_flag'):
                response = self.api.ok('POST', f'/productions/{production_id}/sync-knowledge',
                                       {'sync_to_knowledge_flag': False})
                assert isinstance(response, dict) and response.get('sync_to_knowledge_flag') is False, \
                    '[PRECONDITION] Cannot reset owned file sync state'
                if response.get('task_id') and str(response['task_id']) not in self.tasks:
                    self.tasks.append(str(response['task_id']))
                self.note('automatic_sync_reset', production_id=production_id, result=response)
            current = next(x for x in self.api.files(file['space_id'])
                           if str(x['production_id']) == production_id)
            assert current.get('sync_to_knowledge_flag') is False, \
                '[PRECONDITION] Owned fixture is still synced'

    def note(self,kind,**data):
        self.notes.append({'kind':kind,**data});self.api.rt.event(kind,**data)
        self.persist()
    def persist(self):
        obj={'root_id':self.root,'root_name':self.name,'project_ids':self.projects,'conversation_ids':self.conversations,'conversation_spaces':self.conversation_spaces,'group_ids':self.groups,'disbanded_space_ids':self.disbanded_spaces,'space_ids':self.spaces,'managed_space_ids':sorted(self.managed_space_ids),'production_ids':self.productions,'connector_ids':self.connectors,'task_ids':self.tasks,'retained':self.retained,'notes':self.notes}
        (self.artifact_dir/'data.json').write_text(json.dumps(self.api.rt.settings.redactor.clean_data(obj),ensure_ascii=False,indent=2),encoding='utf-8')
    def cleanup(self,failed=False):
        if self.api.rt.api.unavailable_reason:
            self.retained=True
            self.note('cleanup_deferred',reason='Playwright connection unavailable; retain registered IDs for cleanup/retest')
            self.api.rt.cleanup.append({'case':self.api.rt.case,'resource':'folder_business_data','root_id':self.root,'status':'cleanup_pending','issues':['Playwright connection unavailable']})
            return
        issues=[]
        for cid in self.connectors:
            try:
                self.api.ok('POST',f'/connector-configs/{cid}/disable',{'disabled':True})
                if not failed:self.api.ok('DELETE',f'/connector-configs/{cid}')
            except Exception as e:issues.append(str(e))
        if not failed:
            for tid in self.tasks:
                try:
                    r=self.api.call('DELETE',f'/tasks/{tid}?delete_outputs=true')
                    if not r.ok and r.code not in (40400,40401):issues.append(f'delete task {tid}: {r.code}')
                except Exception as e:issues.append(str(e))
        if failed:
            self.retained=True;self.note('reproduction_retained',reason='test failed; preserve case root and descendants',cleanup_issues=issues)
        else:
            for project in self.projects:
                try:
                    self.api.ok('DELETE',f'/projects/{project}?keep_space=false&keep_group=false')
                    check=self.api.call('GET',f'/projects/{project}')
                    if check.ok and check.data.get('entity_status')=='active':issues.append(f'project remains active: {project}')
                except Exception as e:issues.append(str(e))
            for conv in self.conversations:
                try:
                    self.api.ok('POST',f'/conversations/{conv}/disband',{'keep_space':self.conversation_spaces.get(conv) in self.managed_space_ids})
                    if self.conversation_spaces.get(conv):self.disbanded_spaces.append(self.conversation_spaces[conv])
                except Exception as e:issues.append(str(e))
            # Delete/purge only IDs allocated by this case, never purge an account-wide trash.
            for sid in reversed(self.spaces):
                if sid in self.managed_space_ids:
                    self.note('managed_space_cleanup_excluded',space_id=sid,reason='System-managed conversation/Agent space; no direct delete or purge')
                    continue
                api=self.owners.get(sid,self.api)
                try:
                    live=api.call('GET',f'/spaces/{sid}')
                    if live.ok and sid not in self.disbanded_spaces and live.data.get('entity_status') not in ('recycled','deleted'):api.ok('DELETE',f'/spaces/{sid}')
                    r=api.call('DELETE',f'/spaces/{sid}/purge')
                    if not r.ok and r.code not in (40400,40401):issues.append(f'purge space {sid}: {r.code}')
                except Exception as e:issues.append(str(e))
            for gid in self.groups:
                try:
                    self.api.delete_owned_group(gid)
                except Exception as e:issues.append(str(e))
            for pid in self.productions:
                api=self.owners.get(pid,self.api)
                try:
                    live=api.call('GET',f'/productions/{pid}')
                    if live.ok:api.delete_file(pid)
                    r=api.call('DELETE',f'/productions/{pid}/purge')
                    if not r.ok and r.code not in (40400,40401):issues.append(f'purge production {pid}: {r.code}')
                except Exception as e:issues.append(str(e))
            self.note('business_cleanup',issues=issues)
        self.api.rt.cleanup.append({'case':self.api.rt.case,'resource':'folder_business_data','root_id':self.root,'status':'retained_for_regression' if failed else 'cleanup_failed' if issues else 'deleted_and_purged','issues':issues})
        self.persist()
        assert not issues,'Business cleanup failed: '+str(issues)
