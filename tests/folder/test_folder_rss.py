"""RSS real collector and configuration lifecycle; no mocked feeds."""
import html,json,re,time
from pathlib import Path
import pytest
from playwright.sync_api import expect, TimeoutError as PlaywrightTimeoutError
from support.auth_api import result,require_success
pytestmark=[pytest.mark.folder,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

def create_rss(d,ui,require_articles=True):
    p=ui.page
    ui.win.get_by_role('navigation',name='我的空间',exact=True).get_by_role('button',name='数据源',exact=True).click()
    # The connector marketplace was renamed from 数据源广场 to 新连接.
    ui.win.get_by_role('tab',name=re.compile(r'^(?:数据源广场|新连接)$')).click()
    # The marketplace renders one card per channel; the create control is named
    # 新建「RSS」数据源, replacing the older 填写参数并创建 button on the card.
    create=p.get_by_role('button',name='新建「RSS」数据源',exact=True).or_(
        p.get_by_role('button',name='RSS',exact=True).locator('..')
        .get_by_role('button',name='填写参数并创建'))
    create.click()
    dialog=p.get_by_role('dialog').last
    expect(dialog).to_be_visible()
    # Animation.finished can resolve before rc-motion runs afterOpenChange/resetFields.
    # Wait for the motion classes to disappear, then let the resulting render finish.
    dialog.evaluate('''async el => {await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))); await Promise.allSettled(el.getAnimations({subtree:true}).map(a=>a.finished));}''')
    expect(dialog).not_to_have_class(re.compile(r'ant-zoom-(?:appear|enter)(?:-active|-prepare)?(?:\s|$)'))
    dialog.evaluate('''async () => {await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));}''')
    # The redesigned dialog validates a feed with 检测并添加: that click POSTs the
    # preview and turns the source into an editable card inside the same dialog.
    url_box=dialog.get_by_role('textbox',name='订阅源地址',exact=True)
    def type_into(box,text):
        # These controlled inputs discard programmatic values, so type like a user.
        box.click();p.keyboard.press('Control+A');p.keyboard.type(text,delay=15)
        expect(box).to_have_value(text)
    urls=[x.strip() for x in Path('rss订阅链接.txt').read_text(encoding='utf-8-sig').splitlines() if x.strip()]
    preview={}
    for url in urls:
        type_into(url_box,url)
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
                dialog.get_by_role('button',name='检测并添加',exact=True).click()
            preview=require_success(result(cap.value),'RSS preview')
        except PlaywrightTimeoutError:
            d.note('rss_preview_timeout',requests_sent=sent,request_failures=failed,
                   url_fields=[url_box.input_value()],validation_errors=dialog.locator('.ant-form-item-explain-error').all_text_contents())
            raise
        finally:
            p.remove_listener('request',on_request);p.remove_listener('requestfailed',on_failed)
        d.note('rss_preview',response=preview,url=url)
        if preview.get('ok') and any(x.get('items') for x in preview.get('sources',[])):break
    # Lifecycle can still be tested if upstream feeds are inaccessible.
    if require_articles:
        assert preview.get('ok') and any(x.get('items') for x in preview.get('sources',[])), '[PRODUCT/DEPENDENCY] None of the supplied RSS feeds returned accessible articles'
    # The output picker is one lazy tree capped at 1000 space nodes with no search
    # box; this account already owns more, so the space created by this run is cut
    # off the list and cannot be selected. Configure the form default (我的文件, the
    # parent of the case space) and name the config separately, because a config
    # whose name equals an existing folder fails with 40900 空间名称已存在.
    home=str(d.api.ok('GET',f'/spaces/{d.root}')['parent_id'])
    cfg_name=d.name+'R'  # the form caps the config name at 20 characters
    type_into(dialog.locator('#config_name'),cfg_name)
    type_into(dialog.locator('#config_json_limit'),'2')
    # Fresh form defaults to daily 08:00; manual run below is the only intentional run.
    with p.expect_response(lambda r:r.url.endswith('/connector-configs') and r.request.method=='POST') as cap:
        dialog.get_by_role('button',name=re.compile(r'^保\s*存$')).click()
    submitted=cap.value.request.post_data_json
    d.note('rss_create_exchange',request=submitted,response=cap.value.text()[:2000])
    cfg=require_success(result(cap.value),'create RSS');cid=str(cfg['config_id'])
    d.connectors.append(cid)
    if cfg.get('task_id'):d.tasks.append(str(cfg['task_id']))
    d.note('rss_created',config=cfg)
    detail=d.api.ok('GET',f'/connector-configs/{cid}')
    out=str(detail['output_space_id'])
    assert out==str(submitted.get('output_space_id')),'[PRODUCT] Saved config ignored the output space submitted by the form'
    if out==home:
        # Older builds keep 我的文件 itself as the output space.
        created=None
    else:
        target=d.api.ok('GET',f'/spaces/{out}')
        assert str(target.get('parent_id'))==home and target.get('name')==cfg_name,'[PRODUCT] RSS output space is neither 我的文件 nor the config folder inside it'
        created=out
    assert not detail.get('auto_ingest_flag'),'Unexpected automatic knowledge synchronization'
    if not created:
        created=next((str(x['id']) for x in d.api.folders(home) if x['name']==cfg_name),None)
        assert created,'[PRODUCT] RSS config did not create its output folder in the chosen space'
    d.spaces.append(created);d.persist()
    return cid,cfg_name,created,preview

def card(ui,name):return ui.win.locator('article.data-source-entry').filter(has_text=name)
def menu(ui,name,label):
    # Actions moved from a 操作 dropdown into icon buttons on the entry itself.
    labels={'立即执行':'立即执行','停用':'暂停自动采集',
            '启用':re.compile(r'(?:恢复|开始|开启)自动采集'),'打开输出空间':'打开输出空间','删除':'删除'}
    card(ui,name).get_by_role('button',name=labels.get(label,label)).first.click()

@pytest.mark.case('FOLDER-030')
def test_rss_ui_collect_real_articles_and_read_outputs(case_data,folder_ui):
    d=case_data;ui=folder_ui;cid,name,out,preview=create_rss(d,ui)
    ui.win.get_by_role('tab',name=re.compile(r'^(?:我的数据源|已连接)$')).click()
    expect(card(ui,name)).to_be_visible()
    menu(ui,name,'立即执行')
    ui.page.get_by_role('dialog').get_by_role('button',name='立即执行',exact=True).click()
    end=time.monotonic()+180;detail={}
    while time.monotonic()<end:
        detail=d.api.ok('GET',f'/connector-configs/{cid}')
        if detail.get('last_run_status') in ('failed','succeeded','success'):break
        ui.page.wait_for_timeout(2000)
    d.note('rss_terminal',detail=detail)
    files=d.api.files(out)
    d.productions.extend(str(x['production_id']) for x in files);d.persist()
    assert detail.get('last_run_status') in ('succeeded','success'),'[PRODUCT] RSS collection did not succeed: '+json.dumps(detail.get('last_error'),ensure_ascii=False)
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
        summaries=[v for v in summaries if len(v)>=20]
        assert summaries,'[DEPENDENCY] RSS preview contains no substantial body to compare'
        # The preview can prepend publisher text absent from the extracted article.
        # Compare a substantial contiguous body fragment, excluding title/metadata.
        fragments=[v[start:start+min(40,len(v))] for v in summaries for start in range(len(v)-min(40,len(v))+1)]
        matched=next((fragment for fragment in fragments if fragment in actual_body),'')
        assert matched,'[PRODUCT] RSS body has no substantial fragment from its source preview summary'
        verified.append({'production_id':str(f['production_id']),'file_name':f['file_name'],'matched_urls':[x['url'] for x in matching],'body_fragment':matched,'bytes':len(content.encode())})
    d.note('rss_outputs_verified',outputs=verified)
    menu(ui,name,'打开输出空间')
    expect(ui.card(files[0]['file_name'])).to_be_visible()

@pytest.mark.case('FOLDER-031')
def test_rss_ui_disable_enable_delete_configuration(case_data,folder_ui):
    d=case_data;ui=folder_ui;cid,name,out,_=create_rss(d,ui,require_articles=False)
    ui.win.get_by_role('tab',name=re.compile(r'^(?:我的数据源|已连接)$')).click();expect(card(ui,name)).to_be_visible()
    status=card(ui,name).locator('.data-source-status')
    menu(ui,name,'停用')
    expect(status).to_contain_text(re.compile('暂停|停用|已停'))
    assert d.api.ok('GET',f'/connector-configs/{cid}')['entity_status']=='disabled'
    menu(ui,name,'启用')
    expect(status).not_to_contain_text(re.compile('暂停|停用|已停'))
    assert d.api.ok('GET',f'/connector-configs/{cid}')['entity_status']!='disabled'
    menu(ui,name,'删除')
    ui.page.get_by_role('dialog').get_by_role('button',name=re.compile(r'删\s*除')).click()
    expect(card(ui,name)).to_have_count(0)
    assert not d.api.call('GET',f'/connector-configs/{cid}').ok,'[PRODUCT] Deleted connector remains readable'
    d.connectors.remove(cid);d.persist()
