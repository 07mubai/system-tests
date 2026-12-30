"""RSS real collector and configuration lifecycle; no mocked feeds."""
import html,json,re,time
from pathlib import Path
import pytest
from playwright.sync_api import expect, TimeoutError as PlaywrightTimeoutError
from support.auth_api import result,require_success
pytestmark=[pytest.mark.folder,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

def type_into(page,box,text):
    # The compact dialog uses controlled inputs that require keyboard events.
    box.click();page.keyboard.press('Control+A');page.keyboard.type(text,delay=15)
    expect(box).to_have_value(text)

def create_rss(d,ui,require_articles=True):
    p=ui.page
    ui.win.get_by_role('complementary').get_by_role('button',name='数据源',exact=True).click()
    ui.win.get_by_role('tab',name=re.compile(r'^(?:数据源广场|新连接)$')).click()
    entry=p.get_by_role('button',name='新建「RSS」数据源',exact=True)
    if entry.is_visible():entry.click()
    else:
        p.get_by_role('listitem').filter(has=p.get_by_role('button',name='RSS',exact=True)).get_by_role('button',name='填写参数并创建',exact=True).click()
    dialog=p.get_by_role('dialog').last
    expect(dialog).to_be_visible()
    # Animation.finished can resolve before rc-motion runs afterOpenChange/resetFields.
    # Wait for the motion classes to disappear, then let the resulting render finish.
    dialog.evaluate('''async el => {await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))); await Promise.allSettled(el.getAnimations({subtree:true}).map(a=>a.finished));}''')
    expect(dialog).not_to_have_class(re.compile(r'ant-zoom-(?:appear|enter)(?:-active|-prepare)?(?:\s|$)'))
    dialog.evaluate('''async () => {await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));}''')
    detect=dialog.get_by_role('button',name='检测并添加',exact=True)
    current_form=detect.count()>0
    compact_form=dialog.get_by_role('button',name=re.compile(r'^保\s*存$')).count()>0
    config_name=d.name+'R' if compact_form else d.name
    if not current_form:
        dialog.get_by_role('button',name='添加一项',exact=True).click()
    url_field=dialog.get_by_role('textbox',name='订阅源地址' if current_form else 'https://…',exact=True)
    urls=[x.strip() for x in Path('rss订阅链接.txt').read_text(encoding='utf-8-sig').splitlines() if x.strip()]
    preview={}
    for url in urls:
        if compact_form:type_into(p,url_field,url)
        else:url_field.fill(url)
        expect(url_field).to_have_value(url)
        limit=dialog.locator('#config_json_limit') if compact_form else dialog.get_by_role('spinbutton',name='单次扫描上限',exact=True)
        if compact_form:type_into(p,limit,'2')
        else:limit.fill('2')
        expect(limit).to_have_value('2')
        expect(url_field).to_have_value(url)
        sent=[];failed=[]
        def is_preview(request):
            return '/connector-configs/preview' in request.url and request.method=='POST'
        def on_request(request):
            if is_preview(request):sent.append({'method':request.method,'url':request.url})
        def on_failed(request):
            if is_preview(request):failed.append(request.failure)
        p.on('request',on_request);p.on('requestfailed',on_failed)
        try:
            with p.expect_response(lambda r:is_preview(r.request),timeout=90000) as cap:
                (detect if current_form else dialog.get_by_role('button',name='测试连接并预览')).click()
            preview=require_success(result(cap.value),'RSS preview')
        except PlaywrightTimeoutError:
            d.note('rss_preview_timeout',requests_sent=sent,request_failures=failed,
                   url_fields=url_field.evaluate_all('(els)=>els.map(el=>el.value)'),
                   scan_limit=limit.input_value(),validation_errors=dialog.locator('.ant-form-item-explain-error').all_text_contents())
            raise
        finally:
            p.remove_listener('request',on_request);p.remove_listener('requestfailed',on_failed)
        d.note('rss_preview',response=preview,url=url)
        if current_form and preview.get('ok') and any(x.get('ok') and not x.get('skipped') for x in preview.get('sources',[])):
            expect(url_field).to_have_value('')
            expect(dialog.get_by_text(url,exact=True)).to_be_visible()
            break
        if not current_form and preview.get('ok') and any(x.get('items') for x in preview.get('sources',[])):break
    # Lifecycle can still be tested if upstream feeds are inaccessible.
    if require_articles:
        assert preview.get('ok') and any(x.get('items') for x in preview.get('sources',[])), '[PRODUCT/DEPENDENCY] None of the supplied RSS feeds returned accessible articles'
    if not compact_form:
        dialog.get_by_role('button',name=re.compile('collapsed 更多设置')).click()
        dialog.locator('#config_name').fill(config_name)
    else:type_into(p,dialog.locator('#config_name'),config_name)
    if compact_form:
        # Retain the other deployed dialog's account-home output convention.
        parent=str(d.api.ok('GET',f'/spaces/{d.root}')['parent_id'])
    elif current_form:
        # Managed sources create a named child of the selected parent. The current
        # My Files parent is the super Agent home, distinct from the account home.
        parent=str(d.api.ok('GET','/agents/super')['home_space_id'])
    else:
        parent=d.root
        dialog.locator('#output_space_id').fill(d.name)
        p.locator('.ant-select-item-option').filter(has_text=d.name).click()
    with p.expect_response(lambda r:r.url.endswith('/connector-configs') and r.request.method=='POST') as cap:
        save=dialog.get_by_role('button',name=re.compile(r'^保\s*存$')) if compact_form else dialog.get_by_role('button',name='完成连接',exact=True)
        save.click()
    submitted=cap.value.request.post_data_json
    cfg=require_success(result(cap.value),'create RSS');cid=str(cfg['config_id'])
    d.connectors.append(cid)
    if cfg.get('task_id'):d.tasks.append(str(cfg['task_id']))
    d.note('rss_created',config=cfg)
    detail=d.api.ok('GET',f'/connector-configs/{cid}')
    output=str(detail['output_space_id'])
    assert output==str(submitted.get('output_space_id')),'[PRODUCT] Saved config ignored the output space submitted by the dialog'
    if current_form:
        # Register only the newly created child; never register the Agent home.
        assert output not in (parent,d.root),'[PRODUCT] RSS did not create a dedicated output folder'
        folder=d.api.ok('GET',f'/spaces/{output}')
        assert str(folder.get('parent_id'))==parent and folder.get('name')==config_name, '[PRODUCT] RSS output folder location/name mismatch'
        d.spaces.append(output)
    else:
        assert output==d.root,'[PRODUCT] RSS output directory mismatch'
    if detail.get('task_id') and str(detail['task_id']) not in d.tasks:
        d.tasks.append(str(detail['task_id']))
    d.note('rss_output_folder',space_id=output,parent_id=parent,managed=current_form)
    assert not detail.get('auto_ingest_flag'),'Unexpected automatic knowledge synchronization'
    expect(dialog).not_to_be_visible(timeout=30000)
    return cid,config_name,preview,output,current_form,current_form and not compact_form

def card(ui,cid,name):
    legacy=ui.page.locator(f'article[data-config-id="{cid}"]')
    current=ui.win.get_by_role('listitem').filter(has=ui.page.get_by_role('button',name=name,exact=True))
    return legacy.or_(current)

def action(ui,cid,name,label):
    source=card(ui,cid,name)
    menu_button=source.get_by_role('button',name='操作',exact=True)
    if menu_button.count():
        menu_button.click()
        ui.page.get_by_role('menuitem',name=label,exact=True).click()
    else:
        names={'停用':r'^(?:停用|禁用|暂停)(?:更新|自动采集)?$','启用':r'^(?:启用|恢复|开始|开启)(?:更新|自动采集)?$'}
        source.get_by_role('button',name=re.compile(names[label]) if label in names else label,exact=True).click()

def wait_collection(d,ui,cid):
    end=time.monotonic()+180;detail={}
    while time.monotonic()<end:
        detail=d.api.ok('GET',f'/connector-configs/{cid}')
        if detail.get('last_run_status') in ('failed','succeeded','success'):break
        ui.page.wait_for_timeout(2000)
    d.note('rss_terminal',detail=detail)
    assert detail.get('last_run_status') in ('succeeded','success'),'[PRODUCT] RSS collection did not succeed: '+json.dumps(detail.get('last_error'),ensure_ascii=False)
    return detail

@pytest.mark.case('FOLDER-030')
def test_rss_ui_collect_real_articles_and_read_outputs(case_data,folder_ui):
    d=case_data;ui=folder_ui;cid,name,preview,output,current_form,initial_run=create_rss(d,ui)
    ui.win.get_by_role('tab',name=re.compile(r'^(?:我的数据源|已连接)$')).click()
    expect(card(ui,cid,name)).to_be_visible()
    # New managed sources immediately run once on creation. Wait for that run
    # before exercising the explicit run action so two runs never overlap.
    if initial_run:wait_collection(d,ui,cid)
    run_button=card(ui,cid,name).get_by_role('button',name='立即执行',exact=True)
    if current_form:expect(run_button).to_be_enabled(timeout=30000)
    task_id=str(d.api.ok('GET',f'/connector-configs/{cid}')['task_id'])
    before=d.api.ok('GET',f'/tasks/{task_id}/instances?page=1&page_size=100')
    previous={str(row['instance_id']) for row in before.get('list',[])}
    with ui.page.expect_response(lambda r:f'/connector-configs/{cid}/run' in r.url and r.request.method=='POST') as cap:
        action(ui,cid,name,'立即执行')
        ui.page.get_by_role('dialog').get_by_role('button',name='立即执行',exact=True).click()
    run=require_success(result(cap.value),'run RSS')
    d.note('rss_manual_run',response=run)
    # Read the instance created by this action; a stale last_run_status may still
    # describe the completed initial run until the worker claims the next one.
    task_id=str(run.get('task_id') or d.api.ok('GET',f'/connector-configs/{cid}')['task_id'])
    end=time.monotonic()+180;instance={}
    while time.monotonic()<end:
        history=d.api.ok('GET',f'/tasks/{task_id}/instances?page=1&page_size=1')
        rows=history.get('list',[]) if isinstance(history,dict) else history
        instance=next((row for row in rows if str(row['instance_id']) not in previous),{})
        if instance.get('status') in ('succeeded','failed','cancelled'):break
        ui.page.wait_for_timeout(2000)
    d.note('rss_manual_instance',instance=instance)
    assert instance.get('status')=='succeeded','[PRODUCT] RSS manual collection did not succeed: '+json.dumps(instance,ensure_ascii=False)
    wait_collection(d,ui,cid)
    files=d.api.files(output)
    d.productions.extend(str(x['production_id']) for x in files);d.persist()
    assert files,'[PRODUCT] RSS succeeded but output directory is empty'
    items=[item for src in preview.get('sources',[]) for item in src.get('items',[])]
    verified=[]
    for f in files:
        content=d.api.download(f).decode('utf-8')
        matching=[i for i in items if i.get('url') and i['url'] in content]
        assert matching,'[PRODUCT] Output article link not associated with preview feed items'
        assert len(content)>150,'[PRODUCT] RSS output has no substantial body'
        def normalized(value):
            text=html.unescape(re.sub(r'<[^>]+>','',value or ''))
            return ''.join(c.casefold() for c in text if c.isalnum())
        actual=normalized(content)
        assert '\n---\n' in content,'[PRODUCT] RSS output has no article body section'
        actual_body=normalized(content.split('\n---\n',1)[1])
        title_matches=[i for i in matching if normalized(i.get('title')) and normalized(i['title']) in actual]
        assert title_matches,'[PRODUCT] RSS output is missing its source article title'
        summaries=[normalized(i.get('summary')) for i in title_matches]
        # Some deployed previews expose only a short lead; compare all of that
        # lead when it is shorter than 40 characters, retaining the upstream
        # twelve-character minimum for those deployments.
        summaries=[v for v in summaries if len(v)>=12]
        assert summaries,'[DEPENDENCY] RSS preview contains no substantial body to compare'
        # The preview can prepend publisher text absent from the extracted article.
        # Compare a substantial contiguous body fragment, excluding title/metadata.
        fragments=[v[start:start+min(40,len(v))] for v in summaries for start in range(len(v)-min(40,len(v))+1)]
        matched=next((fragment for fragment in fragments if fragment in actual_body),'')
        assert matched,'[PRODUCT] RSS body has no substantial fragment from its source preview summary'
        verified.append({'production_id':str(f['production_id']),'file_name':f['file_name'],'matched_urls':[x['url'] for x in matching],'body_fragment':matched,'bytes':len(content.encode())})
    d.note('rss_outputs_verified',outputs=verified)
    action(ui,cid,name,'打开输出空间')
    expect(ui.card(files[0]['file_name'])).to_be_visible()
    ui.screenshot(d.artifact_dir/'rss-outputs.png')

@pytest.mark.case('FOLDER-031')
def test_rss_ui_disable_enable_delete_configuration(case_data,folder_ui):
    d=case_data;ui=folder_ui;cid,name,_,output,current_form,initial_run=create_rss(d,ui,require_articles=False)
    ui.win.get_by_role('tab',name=re.compile(r'^(?:我的数据源|已连接)$')).click();expect(card(ui,cid,name)).to_be_visible()
    if initial_run:wait_collection(d,ui,cid)
    if current_form:
        # New sources default to one-shot/manual updates (paused). Start from enabled.
        if d.api.ok('GET',f'/connector-configs/{cid}')['entity_status']=='disabled':
            action(ui,cid,name,'启用')
            expect(card(ui,cid,name).get_by_role('button',name=re.compile(r'^(?:禁用|暂停)(?:更新|自动采集)?$'))).to_be_visible()
    action(ui,cid,name,'停用')
    if current_form:
        expect(card(ui,cid,name).get_by_role('button',name=re.compile(r'^(?:启用|恢复(?:更新|自动采集)?)$'))).to_be_visible()
    else:expect(card(ui,cid,name).locator('[data-state]')).to_have_attribute('data-state','off')
    assert d.api.ok('GET',f'/connector-configs/{cid}')['entity_status']=='disabled'
    action(ui,cid,name,'启用')
    if current_form:
        expect(card(ui,cid,name).get_by_role('button',name=re.compile(r'^(?:禁用|暂停)(?:更新|自动采集)?$'))).to_be_visible()
    else:expect(card(ui,cid,name).locator('[data-state]')).to_have_attribute('data-state','on')
    assert d.api.ok('GET',f'/connector-configs/{cid}')['entity_status']!='disabled'
    ui.screenshot(d.artifact_dir/'rss-resumed.png')
    d.note('rss_lifecycle_before_delete',snapshot=card(ui,cid,name).aria_snapshot())
    action(ui,cid,name,'删除')
    ui.page.get_by_role('dialog').get_by_role('button',name=re.compile(r'删\s*除')).click()
    expect(card(ui,cid,name)).to_have_count(0)
    assert not d.api.call('GET',f'/connector-configs/{cid}').ok,'[PRODUCT] Deleted connector remains readable'
    d.note('rss_config_deleted',config_id=cid)
    d.connectors.remove(cid);d.persist()
