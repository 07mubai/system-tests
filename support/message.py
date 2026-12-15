"""Messages page objects and owned-resource ledger; no credentials are persisted."""
import json, re, time, uuid
from urllib.parse import quote
from playwright.sync_api import expect, TimeoutError as PlaywrightTimeoutError
from support.folder import FolderAPI, CaseData
from support.onboarding import install_tour_skipper
from support.auth_api import result, require_success


def rows(data):
    if isinstance(data,list): return data
    return (data or {}).get('list',(data or {}).get('items',[]))


class MessageAPI(FolderAPI):
    def messages(self,cid,limit=100):
        return self.ok('GET',f'/conversations/{cid}/messages?limit={limit}&direction=older&mark_read=false&include_timeline=true')
    def send(self,cid,text,**kwargs):
        return self.ok('POST',f'/conversations/{cid}/messages',{'content':text,'message_type':'text','client_msg_id':'c_'+uuid.uuid4().hex,**kwargs})
    def search(self,cid,text):
        return rows(self.ok('GET',f'/conversations/{cid}/messages/search?limit=50&keyword={quote(text)}'))
    def one(self,cid,text,message_id=None,timeout=10):
        # A successful POST may precede visibility in the message-list read.
        # Keep the server-issued ID filter so retained prompts cannot match.
        deadline=time.monotonic()+timeout
        while True:
            matches=[m for m in rows(self.messages(cid)) if m.get('content')==text
                     and (message_id is None or str(m.get('message_id'))==str(message_id))]
            if matches or time.monotonic()>=deadline:
                break
            time.sleep(min(0.25,max(0,deadline-time.monotonic())))
        assert len(matches)==1,f'[BUSINESS] Expected exactly one persisted message, got {len(matches)} (message_id={message_id})'
        return matches[0]
    def conversation(self,cid):
        matches=[c for c in rows(self.ok('GET','/conversations')) if str(c['id'])==str(cid)]
        assert len(matches)==1,'[BUSINESS] Conversation absent from current member list'
        return matches[0]
    def execution(self,cid,trigger_id):
        data=self.messages(cid)
        replies=[m for m in rows(data) if m.get('sender_type')=='agent' and str(m.get('reply_to_message_id'))==str(trigger_id)]
        return {'replies':replies,'active_turns':data.get('active_turns',[]),'tasks':self.ok('GET',f'/tasks?conversation_id={cid}')}
    def denied(self,method,path,body=None):
        r=self.call(method,path,body)
        assert r.code in (40100,40101,40300,40400,40401,40900),f'[BUSINESS] Expected explicit denial, got HTTP {r.status} / code {r.code}'
        return r


class MessagePage:
    def __init__(self,page,api,ledger):
        self.page,self.api,self.data=page,api,ledger
        install_tour_skipper(page,lambda control:ledger.note('onboarding_dismissed',control=control))
    @property
    def win(self):return self.page.locator('.ds-window[data-app-id="message"]').last
    @property
    def main(self):return self.win.get_by_role('main').first
    @property
    def editor(self):return self.main.get_by_role('textbox').last
    def launch(self):
        entry=self.page.get_by_role('button',name='消息',exact=True)
        expect(entry).to_be_visible(timeout=60000)
        # Dock clicks toggle an already visible window into the minimized state.
        if not self.win.is_visible() or 'shadow-widget' in (self.win.get_attribute('class') or '').split():
            # A visible background window still needs a normal Dock click to focus it.
            entry.click(timeout=30000)
        expect(self.win).to_be_visible(timeout=30000)
        return self
    def open_desktop(self):
        started=time.monotonic()
        try:
            # The desktop can mount before DOMContentLoaded; wait for actual Dock/window readiness below.
            response=self.page.goto(self.api.rt.settings.base_url,wait_until='commit')
        except Exception as error:
            self.data.note('desktop_navigation',status='failed',error=type(error).__name__,
                           elapsed_seconds=round(time.monotonic()-started,3),url=self.page.url)
            raise
        self.data.note('desktop_navigation',status='committed',wait_until='commit',http_status=response.status if response else None,
                       elapsed_seconds=round(time.monotonic()-started,3),url=self.page.url)
        return self.launch()

    def capture_startup(self,label):
        """Capture the desktop even when no application window has mounted."""
        try:
            snapshot=self.page.locator('body').aria_snapshot(timeout=5000)
            (self.data.artifact_dir/(label+'-desktop.txt')).write_text(
                self.api.rt.settings.redactor.clean(snapshot),encoding='utf-8')
            self.data.note('startup_page',label=label,url=self.page.url,
                           ready_state=self.page.evaluate('document.readyState'))
        except Exception as error:
            self.data.note('startup_capture_failed',label=label,error=type(error).__name__)

    def navigate(self,label):
        nav=self.win.get_by_role('navigation',name='消息导航',exact=True)
        entry=nav.get_by_role('tab',name=label,exact=True)
        expect(entry).to_be_visible(timeout=30000)
        entry.click(timeout=30000)
    def search(self,text):
        # The result list re-renders while the query resolves, so a single fill()
        # can time out on an unstable box after committing only part of the text.
        # Re-issue the fill and verify the committed value instead of assuming
        # failure the moment Playwright gives up waiting.
        box=self.win.get_by_role('textbox',name='搜索会话',exact=True)
        for _ in range(3):
            try:
                box.fill(text,timeout=8000)
            except PlaywrightTimeoutError:
                pass
            if box.input_value(timeout=5000)==text:
                return box
        assert box.input_value()==text,f'[BUSINESS] 搜索会话框未写入「{text}」，实际「{box.input_value()}」'
        return box
    def open(self,conv):
        self.navigate('消息')
        self.search(conv['name'])
        row=self.win.locator(f'[data-conv-id="{conv["id"]}"]')
        row.click()
        expect(row).to_have_class(re.compile(r'bg-msg-conv-active-bg'),timeout=15000)
        if conv.get('conversation_source')=='project_group':
            # Project entries now default to the personal project assistant.
            # Open Discussion before sending a message to the shared project group.
            discussion=self.win.get_by_role('tablist',name='项目视图',exact=True).get_by_role('tab',name='讨论',exact=True)
            discussion.click()
            expect(discussion).to_have_attribute('aria-selected','true')
            expect(self.win.get_by_role('textbox',name=re.compile(r'^在 .+ 频道发言，@ 成员$'))).to_be_visible(timeout=15000)
        else:
            expect(self.editor).to_be_visible(timeout=15000)
        self.data.note('ui_conversation_opened',conversation_id=str(conv['id']))
        return self
    def send(self,conv,text):
        # A previous submission's response can arrive after its message is already
        # readable, so capturing the first POST response may return that older
        # message ID. Match the response carrying this submission's text instead.
        path='/conversations/'+str(conv['id'])+'/messages'
        seen=[]
        def listen(response):
            if path in response.url and response.request.method=='POST':
                seen.append(response)
        self.page.on('response',listen)
        try:
            self.editor.fill(text);self.editor.press('Enter')
            deadline=time.monotonic()+30;data=None
            while time.monotonic()<deadline:
                for response in reversed(seen):
                    try:payload=response.json().get('data') or {}
                    except Exception:continue
                    if isinstance(payload,dict) and payload.get('content')==text and payload.get('message_id'):
                        data=require_success(result(response),'UI send message');break
                if data:break
                self.page.wait_for_timeout(200)
        finally:
            self.page.remove_listener('response',listen)
        if data is None:
            # Surface the actual contract error (for example HTTP 502) when one was observed.
            assert seen, f'[BUSINESS] UI send for {path} produced no response within 30s'
            require_success(result(seen[-1]),'UI send message')
            raise AssertionError('[BUSINESS] UI send response does not match the submitted text')
        self.data.note('message_sent',conversation_id=str(conv['id']),response=data)
        # Markdown can split a multiline message into paragraphs and list nodes.
        # Verify a visible opening line; persistence below still checks the full text.
        if '\n' in text:
            expect(self.main).to_contain_text(text.splitlines()[0],timeout=15000)
        else:
            expect(self.main.get_by_text(text,exact=True).first).to_be_visible(timeout=15000)
        # A retained super-Agent conversation may contain the same prompt from
        # an earlier run. Validate this UI submission by its server-issued ID.
        message_id=data.get('message_id')
        assert message_id is not None,'[CONTRACT] Send response has no message_id'
        return self.api.one(conv['id'],text,message_id=message_id)
    def menu(self,text,action):
        self.main.get_by_text(text,exact=True).last.click(button='right')
        self.page.get_by_role('menuitem',name=action,exact=True).click()
    def panel(self,tab=None):
        if not self.win.get_by_role('dialog').count():
            self.main.get_by_role('button',name='打开会话面板',exact=True).first.click()
        panel=self.win.get_by_role('dialog')
        if tab:
            entry=panel.get_by_role('tablist',name='消息',exact=True).get_by_text(tab,exact=True)
            expect(entry).to_be_visible()
            entry.click()
        return panel
    def close_panel(self):
        panel=self.win.get_by_role('dialog')
        if panel.count(): panel.get_by_role('button',name='关闭面板',exact=True).click()
    def confirm(self,label='确 定'):
        self.page.get_by_role('dialog').last.get_by_role('button',name=re.compile(r'^确\s*定$')).click()
    def reload(self,conv):
        self.page.reload(wait_until='domcontentloaded')
        # This app was open before reload. Wait for desktop window restoration
        # before deciding whether its Dock entry needs a click.
        expect(self.win).to_be_attached(timeout=30000)
        self.launch()
        self.open(conv)
    def open_reference_menu(self):
        # The release renamed the composer entry; match observed accessible labels.
        entry=self.win.get_by_role('button',name='文件、任务',exact=True).or_(
            self.win.get_by_role('button',name='文件、任务 / 技能',exact=True)).or_(
            self.win.get_by_role('button',name='引用 / 技能',exact=True))
        entry.click()

    def reference(self,name):
        self.open_reference_menu()
        folder_tab=self.page.get_by_role('tab',name=re.compile(r'^(文件|文件和文件夹|引用)$'))
        tip=self.page.get_by_role('tooltip').filter(has=folder_tab)
        tip.get_by_role('tab',name=re.compile(r'^(文件|文件和文件夹|引用)$')).click()
        search=tip.get_by_role('textbox',name='搜索文件夹、文件…',exact=True).or_(
            tip.get_by_role('textbox',name='搜索空间、文件…',exact=True))
        search.fill(name)
        title=tip.get_by_role('button',name=name,exact=True)
        expect(title).to_be_visible()
        row=title.locator('..')
        # Actual reference rows expose name / 引用 / 进入 sibling buttons.
        while not row.get_by_role('button',name='引用',exact=True).count():row=row.locator('..')
        row.get_by_role('button',name='引用',exact=True).click()
        tip.get_by_role('button',name=re.compile(r'^(导|插)\s*入$')).click()
        # Focus the composer after insertion to dismiss the floating picker.
        self.editor.click()
        expect(self.main.get_by_role('button',name='移除引用',exact=True)).to_be_visible()
    def agent(self):
        self.navigate('AI 同事')
        discover=self.win.get_by_role('button',name=re.compile(r'^(新助手|创建与发现)$'))
        legacy=self.page.locator('.ds-window[data-app-id="assistant"]:visible').last
        expect(discover.or_(legacy).first).to_be_visible(timeout=30000)
        current=discover.is_visible()
        if current:
            # Discovery/detail views may mount outside the message window.
            app=self.page
            discover.click(timeout=30000)
            app.get_by_role('button',name='自定义助手',exact=True).click(timeout=30000)
        else:
            # Older releases still mount an independent assistant application.
            app=legacy
            custom=app.get_by_role('button',name='自定义 AI 同事',exact=True)
            create=app.get_by_role('button',name='创建 AI 同事',exact=True).first
            expand=app.get_by_role('button',name='展开 AI 同事列表',exact=True)
            expect(custom.or_(create).or_(expand).first).to_be_visible(timeout=30000)
            if not custom.is_visible() and not create.is_visible():expand.click()
            expect(custom.or_(create).first).to_be_visible(timeout=30000)
            if not custom.is_visible():create.click()
            custom.click()
        d=self.page.get_by_role('dialog').last
        expect(d).to_be_visible()
        name='QA'+uuid.uuid4().hex[:12]
        # Current creation starts with an avatar step before the details form.
        if current:
            next_step=d.get_by_role('button',name='选好了，下一步',exact=True)
            name_field=d.get_by_role('textbox',name=re.compile(r'^\*\s*名字$'))
            expect(next_step.or_(name_field).first).to_be_visible(timeout=20000)
            if next_step.is_visible():next_step.click(timeout=30000)
            expect(name_field).to_be_visible(timeout=20000)
        name_input=name_field if current else d.get_by_role('textbox').nth(0)
        description=d.get_by_role('textbox',name='工作定位',exact=True) if current else d.get_by_role('textbox').nth(1)
        name_input.fill(name)
        description.fill('验证系统测试：按用户要求使用真实工具读取文件、生成并保存产物，仅操作用户明确指定的测试资源。')
        try:
            with self.page.expect_response(lambda r:r.url.endswith('/api/v1/agents') and r.request.method=='POST') as pending:
                d.get_by_role('button',name='创建助手' if current else '创建 AI 同事',exact=True).click(timeout=30000)
            agent=require_success(result(pending.value),'UI create dedicated AI colleague')
        except PlaywrightTimeoutError:
            # A submitted click can time out after the server committed. Do not resubmit.
            # Recover only this unique test name into the retention ledger, then fail.
            matches=[a for a in rows(self.api.ok('GET','/agents')) if a.get('agent_name')==name]
            if len(matches)==1:
                owned=matches[0];self.data.agents.append(str(owned['id']))
                self.data.spaces.append(str(owned['home_space_id']))
                self.data.managed_space_ids.add(str(owned['home_space_id']))
                self.data.note('agent_create_timeout_committed',agent_id=str(owned['id']),agent_name=name)
            raise
        self.data.agents.append(str(agent['id']));self.data.spaces.append(str(agent['home_space_id']));self.data.managed_space_ids.add(str(agent['home_space_id']));self.data.persist()
        expect(app.get_by_role('button',name='发消息',exact=True)).to_be_visible(timeout=20000)
        app.get_by_role('button',name='发消息',exact=True).click()
        conv=self.api.ok('POST','/conversations',{'conversation_type':'single','member_type':'agent','member_id':str(agent['id'])})
        self.data.singles.append(str(conv['id']));self.data.single_spaces[str(conv['id'])]=str(conv['space_id']);self.data.spaces.append(str(conv['space_id']));self.data.persist()
        self.open(conv)
        return agent,conv
    def approve_plan(self):
        """Approve only a visible plan in this dedicated test conversation."""
        confirm=self.main.get_by_role('button',name='确认并执行',exact=True)
        if confirm.is_visible():
            confirm.click()
            self.data.note('agent_plan_approved_from_ui')
            return True
        return False

    def assert_agent_not_failed(self,conv,trigger,replies=None):
        """Fail on this message's terminal error while retaining its evidence."""
        if replies is None:
            replies=[m for m in rows(self.api.messages(conv['id']))
                     if m.get('sender_type')=='agent'
                     and str(m.get('reply_to_message_id'))==str(trigger['message_id'])]
        errors=[m for m in replies if m.get('send_error')
                or (m.get('timeline') or {}).get('status') in ('failed','error')]
        if errors:
            self.data.note('agent_terminal_failure',conversation_id=str(conv['id']),
                           trigger_id=str(trigger['message_id']),errors=errors)
            codes=sorted(set(re.findall(r'错误码[：:]\s*(\d+)',
                                       ' '.join(str(m.get('content') or '') for m in errors))))
            suffix=' (code '+', '.join(codes)+')' if codes else ''
            raise AssertionError('[BUSINESS] Agent execution failed'+suffix+'; see data.json')

    def wait_reply(self,conv,trigger,timeout=180):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            self.approve_plan()
            evidence=self.api.execution(conv['id'],trigger['message_id'])
            replies=evidence['replies']
            self.data.note('agent_execution_observed',conversation_id=str(conv['id']),trigger_id=str(trigger['message_id']),**evidence)
            self.assert_agent_not_failed(conv,trigger,replies)
            finished=[m for m in replies if m.get('content') and (m.get('timeline') or {}).get('status')=='completed']
            if finished:return finished
            self.page.wait_for_timeout(2000)
        raise AssertionError(f'[OBSERVATION_TIMEOUT] No associated completed Agent reply after {timeout}s; see timeline/tasks in data.json')


class MessageData(CaseData):
    def __init__(self,*args,**kwargs):
        self.agents=[];self.singles=[];self.deleted_singles=[];self.single_spaces={};self.disbanded=[];self.owner_api=None;self.todos=[];self.dynamics=[];self.relationships=[];self.bases=[];self.sticky_notes=[];self.meetings=[];self.projects=[]
        super().__init__(*args,**kwargs)
    def persist(self):
        super().persist()
        file=self.artifact_dir/'data.json';d=json.loads(file.read_text(encoding='utf-8'))
        d.update(agent_ids=self.agents,single_conversation_ids=self.singles,single_spaces=self.single_spaces,disbanded_conversations=self.disbanded,todo_ids=self.todos,dynamic_ids=self.dynamics,relationships=self.relationships,bitable_base_ids=self.bases,sticky_note_ids=self.sticky_notes,meeting_ids=self.meetings,project_ids=self.projects)
        file.write_text(json.dumps(self.api.rt.settings.redactor.clean_data(d),ensure_ascii=False,indent=2),encoding='utf-8')
    def group(self,member,name=None,agents=()):
        body={'name':name or self.name,'conversation_type':'group','members':[{'member_type':'user','member_id':str(member.user_id)}]+[{'member_type':'agent','member_id':str(x)} for x in agents],'member_dept_ids':[]}
        d=self.api.ok('POST','/conversations',body)
        cid=str(d['id']);self.conversations.append(cid);self.conversation_spaces[cid]=str(d['space_id']);self.spaces.append(str(d['space_id']));self.persist();return d
    def cleanup(self,failed=False):
        issues=[]
        self.managed_space_ids.update(self.single_spaces.values())
        self.managed_space_ids.update(self.conversation_spaces.values())
        # Disable owned schedules even on failure, then retain their reproduction records.
        for tid in self.tasks:
            try:
                task=self.api.call('GET',f'/tasks/{tid}')
                if task.ok and task.data.get('schedule_expr') and task.data.get('entity_status') not in ('disabled','deleted'):
                    stopped=self.api.call('POST',f'/tasks/{tid}/disable',{'disabled':True})
                    if not stopped.ok:issues.append(f'disable owned schedule {tid}: {stopped.code}')
                    else:self.note('owned_schedule_disabled',task_id=tid,retained=failed)
                elif not task.ok and task.code not in (40400,40401):
                    issues.append(f'verify owned task {tid}: {task.code}')
                if task.ok:
                    for instance in rows(self.api.ok('GET',f'/tasks/{tid}/instances')):
                        if instance.get('status') not in ('created','queued','assigned','running'):continue
                        iid=str(instance.get('instance_id') or instance.get('id'))
                        cancelled=self.api.call('POST',f'/tasks/{tid}/cancel',{'instance_id':iid})
                        self.note('owned_task_instance_cancelled',task_id=tid,instance_id=iid,ok=cancelled.ok,retained=failed)
                        if not cancelled.ok:issues.append(f'cancel owned instance {iid}: {cancelled.code}')
                    remaining=rows(self.api.ok('GET',f'/tasks/{tid}/instances'))
                    if any(instance.get('status') in ('created','queued','assigned','running') for instance in remaining):
                        issues.append(f'owned task {tid} still has an active instance')
            except Exception as exc:issues.append(str(exc))
        # Only owned conversations and Agents; stop turns before retaining reproduction data.
        for cid in self.conversations+self.singles:
            try:
                state=self.api.call('GET',f'/conversations/{cid}/messages?limit=1&mark_read=false')
                if state.ok:
                    for turn in (state.data or {}).get('active_turns',[]):
                        if str(turn.get('agent_id')) not in self.agents:continue
                        cancelled=self.api.call('POST',f'/conversations/{cid}/agent-reply/cancel',{'message_id':str(turn['message_id']),'agent_id':str(turn['agent_id'])})
                        self.note('owned_agent_turn_cancelled',conversation_id=cid,turn_id=turn.get('turn_id'),ok=cancelled.ok,code=cancelled.code)
                        if not cancelled.ok:issues.append(f'cancel Agent turn in {cid}: {cancelled.code}')
                for task in rows(self.api.ok('GET',f'/tasks?conversation_id={cid}')):
                    tid=str(task.get('id') or task.get('task_id'))
                    if task.get('status') in ('running','pending','queued','executing'):
                        r=self.api.call('POST',f'/tasks/{tid}/cancel',{})
                        if not r.ok:issues.append(f'cancel {tid}: {r.code}')
                    if not failed:
                        r=self.api.call('DELETE',f'/tasks/{tid}?delete_outputs=true')
                        if not r.ok and r.code not in (40400,40401):issues.append(f'delete task {tid}: {r.code}')
            except Exception as exc:issues.append(str(exc))
        # Stop meetings on both success and failure; only owned IDs are registered.
        for mid in self.meetings:
            r=self.api.call('GET',f'/meetings/{mid}')
            if r.ok and r.data.get('status')=='ongoing':
                ended=self.api.call('POST',f'/meetings/{mid}/end',{})
                if not ended.ok:issues.append(f'end meeting {mid}: {ended.code}')
                r=self.api.call('GET',f'/meetings/{mid}')
            if r.ok and r.data.get('status')=='ended':
                self.note('meeting_history_retained',meeting_id=mid,status='allowed_retained',reason='User permits retaining ended meeting history')
            elif r.ok:
                issues.append(f'meeting {mid} has not ended: {r.data.get("status")}')
            elif r.code not in (40400,40401):
                issues.append(f'verify meeting {mid}: {r.code}')
        if not failed:
            for bid in self.bases:
                r=self.api.call('DELETE',f'/bitable/bases/{bid}')
                if not r.ok and r.code not in (40400,40401):issues.append(f'base cleanup {bid}: {r.code}')
                live=self.api.call('GET',f'/bitable/bases/{bid}')
                if live.ok:issues.append(f'deleted base remains readable: {bid}')
            for nid in self.sticky_notes:
                r=self.api.call('GET',f'/sticky-notes/notes/{nid}')
                if r.ok and r.data.get('status')!='deleted':
                    deleted=self.api.call('POST','/sticky-notes/commands',{'operation_id':str(uuid.uuid4()),'action':'delete','note_id':nid,'expected_version':r.data['version']})
                    if not deleted.ok:issues.append(f'sticky note cleanup {nid}: {deleted.code}')
            for relation in reversed(self.relationships):
                r=self.api.call('DELETE',relation['delete_path'])
                if not r.ok and r.code not in (40400,40401):issues.append(f'relationship cleanup: {r.code}')
            for kind,ids in [('todos',self.todos),('dynamics',self.dynamics)]:
                for rid in ids:
                    r=self.api.call('DELETE',f'/{kind}/{rid}')
                    if not r.ok and r.code not in (40400,40401):issues.append(f'{kind} cleanup {rid}: {r.code}')
            for cid in self.singles:
                sid=self.single_spaces.get(cid)
                if cid not in self.deleted_singles:
                    r=self.api.call('DELETE',f'/conversations/{cid}')
                    if not r.ok and r.code not in (40400,40401):issues.append(f'single cleanup {cid}: {r.code}')
                if sid:
                    # Session spaces are lifecycle-managed: direct delete is explicitly forbidden.
                    if sid in self.spaces:self.spaces.remove(sid)
            for aid in self.agents:
                r=self.api.call('DELETE',f'/agents/{aid}')
                if not r.ok:issues.append(f'agent cleanup {aid}: {r.code}')
            # Conversation/Agent spaces are managed by the platform. Their continued
            # existence is expected and does not imply failed business-data cleanup.
            for cid in list(self.conversations):
                if cid in self.disbanded:continue
                try:
                    self.api.ok('POST',f'/conversations/{cid}/disband',{'keep_space':True})
                    self.disbanded.append(cid)
                    self.note('owned_test_group_disbanded',conversation_id=cid,keep_space=True)
                except Exception as exc:issues.append(str(exc))
            if self.managed_space_ids:
                self.note('managed_space_lifecycle',space_ids=sorted(self.managed_space_ids),
                          status='retained_by_platform',reason='No supported user deletion for conversation/Agent spaces')

        for cid in self.disbanded:
            if cid in self.conversations:self.conversations.remove(cid)
            sid=self.conversation_spaces.get(cid)
            if sid:self.disbanded_spaces.append(sid)
        if issues:self.api.rt.cleanup.append({'case':self.api.rt.case,'resource':'message_business_data','status':'cleanup_failed','issues':issues})
        self.note('message_cleanup',issues=issues,retained=failed)
        super().cleanup(failed)
        assert not issues,'[CLEANUP] '+str(issues)
