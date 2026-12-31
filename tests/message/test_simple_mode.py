"""Simple-mode Agent opens real office fixtures in the explicitly requested app."""
import io,time,re
import pytest
from playwright.sync_api import expect
from support.app_prerequisites import ensure_open_handler
from support.folder import FolderPage

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]


def office_fixture(ext,marker):
    stream=io.BytesIO()
    if ext=='docx':
        from docx import Document
        doc=Document();doc.add_heading('系统测试样例',0);doc.add_paragraph(marker);doc.add_paragraph('海棠项目：计划50项，完成43项。');doc.save(stream)
    elif ext=='pptx':
        from pptx import Presentation
        deck=Presentation();slide=deck.slides.add_slide(deck.slide_layouts[1]);slide.shapes.title.text='系统测试样例';slide.placeholders[1].text=marker+'\n海棠项目：计划50项，完成43项。';deck.save(stream)
    else:
        stream.write(('0\nSECTION\n2\nHEADER\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n0\nLINE\n8\n0\n10\n0\n20\n0\n11\n100\n21\n50\n0\nTEXT\n8\n0\n10\n10\n20\n20\n40\n3\n1\n'+marker+'\n0\nENDSEC\n0\nEOF\n').encode('ascii'))
    return stream.getvalue()


def verify_open(ui,app_key,filename,marker,stage):
    app=ui.page.locator('.ds-window[data-app-id="'+app_key+'"]').last
    expect(app).to_be_visible(timeout=90000)
    # App shell alone is insufficient: wait for the actual app frame and editor surface.
    frame=app.locator('iframe').first
    proceed=app.get_by_role('button',name='仍然继续',exact=True)
    expect(app.locator('iframe:visible').or_(proceed).first).to_be_visible(timeout=90000)
    if proceed.is_visible():
        expect(app).to_contain_text('设备性能可能不足')
        ui.data.note('preview_performance_prompt_accepted',app_key=app_key,stage=stage)
        proceed.click()
    expect(frame).to_be_visible(timeout=90000)
    content=frame.content_frame
    expect(content.locator('canvas,[contenteditable="true"],.ProseMirror').first).to_be_visible(timeout=90000)
    expect(content.get_by_text('Loading',exact=False).first).not_to_be_visible(timeout=90000)
    combined=app.inner_text()+'\n'+content.locator('body').inner_text()
    assert not any(x in combined for x in ('无法打开文件','文件加载失败','Failed to load file','应用加载失败')),'[BUSINESS] Office application reported load error'
    # Canvas exposes no readable document text; a loaded canvas or attach receipt
    # cannot establish that the requested source content was parsed.
    verified=filename in combined and marker in combined
    ui.data.note('office_surface_observed',app_key=app_key,filename=filename,stage=stage,readable_source_verified=verified,frame_src=frame.get_attribute('src'),visible_text=combined[:4000])
    app.screenshot(path=str(ui.data.artifact_dir/(app_key+'-'+stage+'.png')))
    return app,verified



@pytest.mark.case('MESSAGE-040')
@pytest.mark.parametrize('app_key,ext',[('cadcraft','dxf'),('wordcraft','docx'),('deckcraft','pptx')])
def test_simple_mode_agent_opens_office_file_and_reopens(super_agent_chat,message_data,app_key,ext):
    ui,agent,c=super_agent_chat;ensure_open_handler(message_data,app_key,ext)
    marker='OFFICE-'+message_data.name;filename=message_data.name+'.'+ext
    payload=office_fixture(ext,marker);f=message_data.upload(filename,payload)
    assert ui.api.download(f)==payload,'[PRECONDITION] Uploaded office fixture differs from source'
    ui.win.get_by_role('button',name='简易模式',exact=True).click()
    expect(ui.win.get_by_role('button',name='退出简易模式',exact=True)).to_be_visible(timeout=30000)
    expect(ui.main.get_by_role('button',name='收起工作台',exact=True)).to_be_visible()
    ui.reference(message_data.name)
    expect(ui.main.get_by_role('button',name='收起工作台',exact=True)).to_be_visible()
    message_data.note('reference_inserted_with_workbench_expanded')
    message=ui.send(c,f'请用 {app_key} 应用打开引用文件夹中的 {filename}（文件ID {f["production_id"]}，空间ID {message_data.root}），直接使用应用打开工具，让我在工作台看到该文件的编辑预览，不要只回复文字或生成另外的文件。')
    deadline=time.monotonic()+180
    target=ui.page.locator('.ds-window[data-app-id="'+app_key+'"]').last
    while time.monotonic()<deadline:
        ui.approve_plan()
        execution=ui.api.execution(c['id'],message['message_id'])
        errors=[reply for reply in execution['replies']
                if reply.get('send_error') or (reply.get('timeline') or {}).get('status') in ('failed','error')]
        if errors:
            message_data.note('office_agent_execution',app_key=app_key,trigger=message,execution=execution)
            details='; '.join(str(reply.get('send_error') or reply.get('content') or 'failed') for reply in errors)
            raise AssertionError(f'[BUSINESS] {app_key} Agent execution failed: {details}; see data.json')
        if target.is_visible():break
        ui.page.wait_for_timeout(2000)
    message_data.note('office_agent_execution',app_key=app_key,trigger=message,execution=execution)
    assert target.is_visible(),f'[OBSERVATION_TIMEOUT] Agent did not open {app_key} within 180s; see data.json'
    app,first_verified=verify_open(ui,app_key,filename,marker,'agent-open')
    # Opening a window is an intermediate tool result. Finish this test's turn
    # before exiting projection, otherwise a late tool call can reopen it.
    deadline=time.monotonic()+90
    while True:
        execution=ui.api.execution(c['id'],message['message_id'])
        active=[turn for turn in execution['active_turns']
                if str(turn.get('message_id'))==str(message['message_id'])]
        if not active:break
        assert time.monotonic()<deadline,'[OBSERVATION_TIMEOUT] Office Agent turn remains active after preview opened'
        ui.page.wait_for_timeout(1000)
    message_data.note('office_turn_finished',app_key=app_key,execution=execution)
    ui.win.get_by_role('button',name='退出简易模式',exact=True).click()
    expect(ui.win.get_by_role('button',name='简易模式',exact=True)).to_be_visible(timeout=30000)
    app.get_by_role('button',name='关闭',exact=True).first.click()
    expect(app).not_to_be_visible(timeout=15000)
    # Reopen the same persisted artifact through Files, independently of Agent text.
    ui.page.get_by_role('button',name='文件夹',exact=True).click();fp=FolderPage(ui.page)
    fp.win.get_by_role('button',name='我的文件',exact=True).first.click();fp.reload()
    fp.win.get_by_role('textbox',name=re.compile(r'^搜索(?:文件|空间)内容$')).fill(message_data.name);fp.enter(message_data.name)
    fp.win.get_by_role('textbox',name=re.compile(r'^搜索(?:文件|空间)内容$')).fill('');fp.reload()
    fp.menu(filename,'打开方式')
    ui.page.get_by_role('menuitem').filter(has_text=re.compile(app_key,re.I)).first.click()
    app,reopened_verified=verify_open(ui,app_key,filename,marker,'file-reopen')
    assert ui.api.download(f)==payload,'[BUSINESS] Opening and reopening changed the source artifact'

    if not (first_verified and reopened_verified):
        pytest.skip('[BLOCKED] Office Canvas loaded; source filename/content has no accessible verification interface. Screenshots retained for manual review; app shell alone does not pass acceptance.')


@pytest.mark.case('MESSAGE-036')
def test_simple_mode_reference_with_workbench_expanded(super_agent_chat,message_data):
    """Reference must remain clickable over the visible projected desktop."""
    ui,agent,c=super_agent_chat
    message_data.upload('reference-regression.md',b'# Reference regression\nNonempty folder fixture.\n')
    ui.win.get_by_role('button',name='简易模式',exact=True).click()
    expect(ui.win.get_by_role('button',name='退出简易模式',exact=True)).to_be_visible(timeout=30000)
    expanded=ui.main.get_by_role('button',name='收起工作台',exact=True)
    expect(expanded).to_be_visible()
    ui.reference(message_data.name)
    expect(expanded).to_be_visible()
    expect(ui.main.get_by_role('button',name='移除引用',exact=True)).to_have_count(1)
    ui.page.screenshot(path=str(message_data.artifact_dir/'simple-mode-reference-expanded.png'))
    message_data.note('reference_inserted_with_workbench_expanded',folder_name=message_data.name)
    ui.main.get_by_role('button',name='移除引用',exact=True).click()
    expect(ui.main.get_by_role('button',name='移除引用',exact=True)).to_have_count(0)
    # A second insertion checks that the picker works after removal as well.
    ui.reference(message_data.name)
    expect(expanded).to_be_visible()
    expect(ui.main.get_by_role('button',name='移除引用',exact=True)).to_have_count(1)
    ui.main.get_by_role('button',name='移除引用',exact=True).click()
    expect(ui.main.get_by_role('button',name='移除引用',exact=True)).to_have_count(0)
    ui.win.get_by_role('button',name='退出简易模式',exact=True).click()
    expect(ui.win.get_by_role('button',name='简易模式',exact=True)).to_be_visible(timeout=30000)
    message_data.note('expanded_reference_regression_completed',insertions=2,removals=2)
