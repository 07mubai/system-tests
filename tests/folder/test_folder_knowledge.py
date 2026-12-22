"""Real UI submission and task terminal checks. Failure is never xfail."""
import json,re,time
from urllib.parse import urlsplit
import pytest
from playwright.sync_api import expect
from tests.folder.test_folder_core import pid

pytestmark=[pytest.mark.folder,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

def sample(name):
    return f"""# {name} 发布回归问题与行动项

## 问题：采购审批附件无法预览
负责人：系统测试组。发现日期：2026-11-18。
复现步骤：登录专用测试账号，打开采购审批，上传合同附件，点击附件预览。
实际结果：预览窗口持续显示加载中，无法读取附件正文。
预期结果：合同正文完整显示，能返回审批页面。
行动项：前端工程师在2026-11-20前检查预览请求及异常提示，后端工程师核对文件权限与对象存储响应。

## 问题：库存报表导出后缺少合计行
复现步骤：进入库存报表，选择本月，导出Excel，检查最后一行。
实际结果：明细齐全但合计数量为空。预期结果：合计行与页面总数一致。
行动项：报表负责人在2026-11-21前修复合计公式，测试组完成导出与页面数值交叉验证。

## 发布前检查
确认采购附件预览修复；确认库存汇总正确；保留上述两个问题的回归记录。
该文档为自动化测试专门创建，内容不代表真实客户信息。
""".encode()

def is_sync_response(response):
    # Diagnostics also contains "sync-knowledge" but returns a boolean.
    return response.request.method == 'POST' and re.fullmatch(
        r'/api/v1/productions/[1-9]\d*/sync-knowledge', urlsplit(response.url).path
    ) is not None


def sync_submission(d, response):
    body=response.json()
    assert response.ok and body.get('code')==0, '[PRODUCT] Sync submission rejected'
    item=body.get('data')
    assert isinstance(item,dict), '[CONTRACT] Sync response data must be an object'
    assert all(item.get(k) for k in ('task_id','instance_id','knowledge_asset_id')), '[CONTRACT] Missing sync identifiers'
    item={**item,'production_id':urlsplit(response.url).path.split('/productions/')[1].split('/')[0]}
    tid=str(item['task_id'])
    if tid not in d.tasks:d.tasks.append(tid)
    d.note('sync_submission',submission=item)
    return item


def monitor(d,submitted,ui):
    # Persist IDs immediately so interruption never loses cleanup/reproduction handles.
    for item in submitted:
        tid=str(item['task_id'])
        if tid not in d.tasks:d.tasks.append(tid)
    d.note('knowledge_submitted',submissions=submitted)
    outcomes=[];deadline=time.monotonic()+210
    while time.monotonic()<deadline:
        outcomes=[]
        for item in submitted:
            tid=str(item['task_id']);task=d.api.ok('GET',f'/tasks/{tid}')
            instances=d.api.ok('GET',f'/tasks/{tid}/instances')
            rows=instances.get('list',instances.get('instances',[])) if isinstance(instances,dict) else instances
            matched=[row for row in rows if str(row.get('instance_id'))==str(item['instance_id'])]
            outcomes.append({'submission':item,'task':task,'instances':matched})
        statuses=[str((x['instances'] or [{}])[0].get('status','')) for x in outcomes]
        if all(x in ('failed','succeeded','cancelled') for x in statuses):break
        ui.page.wait_for_timeout(2000)
    d.note('knowledge_terminal',outcomes=outcomes)
    # Open the actual task manager and the task's details.
    p=ui.page
    # The Dock now calls this app 任务中心; older releases use 任务管理器.
    dock=p.get_by_role('navigation',name='应用 Dock',exact=True)
    entry=dock.get_by_role('button',name=re.compile(r'^(任务中心|任务管理器)$'))
    if not entry.count():
        # Current desktop exposes task management through its running-task widget.
        entry=p.get_by_role('button',name='查看任务',exact=True)
    expect(entry).to_be_visible(timeout=20000)
    d.note('task_app_entry',label=entry.get_attribute('aria-label') or entry.inner_text())
    entry.click(timeout=30000)
    # Task management may be embedded in Message > Automation in current releases.
    win=p.locator('.ds-window').filter(has=p.get_by_role('textbox',name='搜索任务名称或 ID',exact=True))
    expect(win).to_be_visible(timeout=20000)
    for label in ('任务状态','执行方式'):
        group=win.get_by_role('radiogroup',name=label,exact=True)
        if group.count():
            group.get_by_text('全部',exact=True).click()
            expect(group.get_by_role('radio',name='全部',exact=True)).to_be_checked()
    first=outcomes[0];task=first['task'];name=task.get('task_name') or task.get('name') or task.get('title')
    assert name,'Task response contains no display name'
    # Current task cards omit the ID; search by its unique ID and verify the detail ID.
    task_id=str(submitted[0]['task_id'])
    search=win.get_by_role('textbox',name='搜索任务名称或 ID',exact=True);search.fill(task_id)
    if win.get_by_role('listbox',name='任务',exact=True).count():
        options=win.get_by_role('listbox',name='任务',exact=True).get_by_role('option')
    else:
        options=win.get_by_role('button',name='查看任务：'+name,exact=True)
    expect(options).to_have_count(1,timeout=20000)
    options.click(timeout=30000)
    d.note('task_details_opened',snapshot=win.aria_snapshot())
    expect(win.get_by_role('heading',name=name,exact=True)).to_be_visible(timeout=20000)
    expect(win.locator('main')).to_contain_text(re.compile(r'#'+re.escape(task_id)+r'(?!\d)'),timeout=20000)
    win.screenshot(path=str(d.artifact_dir/'task-details.png'),mask=[win.locator('input')])
    (d.artifact_dir/'task-ui.txt').write_text(d.api.rt.settings.redactor.clean(win.aria_snapshot()),encoding='utf-8')
    errors=[]
    for x in outcomes:
        row=(x['instances'] or [{}])[0];status=row.get('status');sub=x['submission']
        if status!='succeeded':errors.append({'task_id':sub['task_id'],'status':status,'error_msg':row.get('error_msg'),'compute_node_id':row.get('compute_node_id')})
        else:
            assert sub.get('knowledge_asset_id'),'Successful sync has no knowledge asset'
            assert row.get('compute_node_id'),'No executing compute node recorded'
            summary=json.loads(row.get('result_summary') or '{}')
            if summary.get('result_category')=='sag_pg_commit':
                assert summary.get('write_status')=='embedded', '[PRODUCT] Knowledge document was not indexed'
                assert summary.get('document_id'), '[PRODUCT] Missing indexed knowledge document ID'
    assert not errors,'[PRODUCT] Knowledge synchronization failed: '+json.dumps(errors,ensure_ascii=False)
    # Both current document-indexing and legacy event projection must open the real knowledge app.
    section=win.get_by_role('region',name='同步产生的事项')
    if section.count():
        section.get_by_role('button').first.click()
    else:
        result=win.get_by_test_id('task-knowledge-result')
        expect(result).to_be_visible()
        result.get_by_role('button',name='查看知识',exact=True).click()
    knowledge=p.locator('.ds-window[data-app-id="knowledge-search"]').last
    expect(knowledge).to_be_visible(timeout=20000)
    knowledge.screenshot(path=str(d.artifact_dir/'knowledge-opened.png'),mask=[knowledge.locator('input,textarea')])
    d.note('knowledge_opened',snapshot=knowledge.aria_snapshot())


def prepare_manual_sync(d,files):
    """Establish the same unsynced fixture used by move regression tests."""
    d.prepare_unsynced(files)


def submit_file(d,ui,name):
    with ui.page.expect_response(is_sync_response) as captured:
        ui.menu(name,'同步知识库')
    return sync_submission(d,captured.value)

@pytest.mark.case('FOLDER-027')
def test_file_sync_to_task_node_and_view_knowledge(case_data,folder_ui):
    """FOLDER-027: successful sync and opening knowledge satisfy acceptance."""
    d=case_data;f=d.upload('bugs.md',sample(d.name));prepare_manual_sync(d,[f]);folder_ui.reload()
    item=submit_file(d,folder_ui,'bugs.md');item['production_id']=pid(f)
    monitor(d,[item],folder_ui)

@pytest.mark.case('FOLDER-028')
def test_folder_recursive_sync_all_files(case_data,folder_ui):
    d=case_data;s=d.folder('同步目录');sub=d.folder('子目录',s['id'])
    files=[d.upload('bugs-main.md',sample(d.name),s['id']),d.upload('bugs-child.md',sample(d.name+'子项'),sub['id'])]
    prepare_manual_sync(d,files)
    ui=folder_ui;ui.reload();responses=[]
    def capture(r):
        if is_sync_response(r):
            responses.append(sync_submission(d,r))
    ui.page.on('response',capture)
    try:
        ui.menu('同步目录','同步知识库')
        ui.page.get_by_role('dialog').get_by_role('button',name=re.compile(r'确\s*定|确\s*认')).click()
        end=time.monotonic()+30
        while len(responses)<len(files) and time.monotonic()<end:ui.page.wait_for_timeout(500)
    finally:ui.page.remove_listener('response',capture)
    d.note('folder_sync_coverage',expected=[pid(f) for f in files],submitted=responses)
    assert {x['production_id'] for x in responses}=={pid(f) for f in files},'[PRODUCT] Recursive sync omitted files'
    monitor(d,responses,ui)

@pytest.mark.case('FOLDER-029')
def test_sync_terminal_state_and_error_are_traceable(case_data,folder_ui):
    d=case_data;f=d.upload('bugs-trace.md',sample(d.name));prepare_manual_sync(d,[f]);folder_ui.reload()
    item=submit_file(d,folder_ui,'bugs-trace.md');item['production_id']=pid(f)
    monitor(d,[item],folder_ui)
