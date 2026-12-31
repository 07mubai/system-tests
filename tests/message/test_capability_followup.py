"""MESSAGE-040: verify super Agent CAD launch and dispatch to an owned custom Agent."""
import re
import time
import pytest
from playwright.sync_api import expect
from support.app_prerequisites import ensure_open_handler
from support.folder import FolderPage
from tests.message.test_simple_mode import office_fixture, verify_open

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

@pytest.mark.case('MESSAGE-040')
def test_cad_installed_super_agent_opens_file(super_agent_chat,message_data):
    ui,super_agent,sc=super_agent_chat;d=message_data
    handler=ensure_open_handler(d,'cadcraft','dxf')
    marker='CAD-'+d.name;filename=d.name+'.dxf';payload=office_fixture('dxf',marker)
    f=d.upload(filename,payload)
    caps=ui.api.ok('GET',f'/agents/{super_agent["id"]}/resolved-capabilities?conversation_id={sc["id"]}')
    d.note('super_resolved_capabilities',agent_id=str(super_agent['id']),capabilities=caps)
    # Opening the same fixture directly proves runtime/handler availability.
    ui.page.get_by_role('button',name='文件夹',exact=True).click();fp=FolderPage(ui.page)
    fp.win.get_by_role('button',name='我的文件',exact=True).first.click();fp.reload()
    fp.win.get_by_role('textbox',name=re.compile(r'^搜索(?:文件|空间)内容$')).fill(d.name);fp.enter(d.name)
    fp.win.get_by_role('textbox',name=re.compile(r'^搜索(?:文件|空间)内容$')).fill('');fp.reload()
    fp.menu(filename,'打开方式')
    ui.page.get_by_role('menuitem').filter(has_text='cadcraft').first.click()
    app,_=verify_open(ui,'cadcraft',filename,marker,'direct-runtime-control')
    app.get_by_role('button',name='关闭',exact=True).first.click()
    def close_cad(app):
        close=app.get_by_role('button',name='关闭',exact=True).first
        if close.is_visible():close.click()
        else:ui.page.get_by_role('tablist',name='工作台标签页',exact=True).get_by_role('button',name='关闭 CADCraft CAD工坊',exact=True).click()
    # Closing CAD reveals the folder workbench; foreground Messages before navigation.
    ui.launch();ui.open(sc)
    simple=ui.win.get_by_role('button',name='简易模式',exact=True)
    if simple.is_visible():simple.click()
    text=f'请用 cadcraft 应用打开文件 {filename}（文件ID {f["production_id"]}，空间ID {d.root}）。请发现并调用真实前台应用打开能力，让我在工作台看到此文件。可以先检索可用工具再执行。只操作这个文件，不要创建其他文件，不要只返回文字。'
    msg=ui.send(sc,text);end=time.monotonic()+180
    app=ui.page.locator('.ds-window[data-app-id="cadcraft"]').last
    while time.monotonic()<end:
        ui.approve_plan()
        if app.is_visible():break
        ui.page.wait_for_timeout(1500)
        state=ui.api.execution(sc['id'],msg['message_id'])
        if state['replies'] and not state['active_turns']:
            statuses=[r.get('timeline',{}).get('status') for r in state['replies'] if isinstance(r.get('timeline'),dict)]
            if statuses and all(s in ('completed','failed','cancelled','done') for s in statuses):break
    opened=app.is_visible()
    d.note('super_cad_launch',agent_id=str(super_agent['id']),conversation_id=str(sc['id']),
           opened=opened,handler=handler,execution=ui.api.execution(sc['id'],msg['message_id']))
    ui.win.screenshot(path=str(d.artifact_dir/'super-cad-result.png'))
    assert opened,'[BUSINESS] Installed CAD was not opened by the user super Agent'
    app,_=verify_open(ui,'cadcraft',filename,marker,'super-agent-open')
    close_cad(app)
    exit_simple=ui.win.get_by_role('button',name='退出简易模式',exact=True)
    if exit_simple.is_visible():exit_simple.click()
    assert ui.api.download(f)==payload,'[BUSINESS] Super Agent CAD launch changed source bytes'


@pytest.mark.case('MESSAGE-040')
def test_super_dispatches_instruction_to_owned_custom_agent(agent_chat,super_agent_chat,message_data):
    """A super reply alone cannot prove that the requested custom Agent executed."""
    ui,custom,cc=agent_chat;d=message_data
    _,super_agent,sc=super_agent_chat
    baseline={str(t['turn_id']) for t in ui.api.ok('GET',f'/agents/{custom["id"]}/replays?limit=20').get('turns',[])}
    marker='DISPATCH-'+d.name
    prompt=(f'请把下面指令实际发给我创建的 AI 同事 {custom["agent_name"]}（Agent ID {custom["id"]}，'
            f'已存在单聊会话 ID {cc["id"]}），让它执行后把结果转交给我：计算 347+586，并回答“{marker} 933”。'
            '请通过真实工具安排指定的 AI 同事执行，不要自己代答，也不要新建其他助手。仅操作这个测试助手。')
    ui.open(sc);trigger=ui.send(sc,prompt);end=time.monotonic()+180
    child=[];execution={}
    while time.monotonic()<end:
        ui.approve_plan()
        child=[t for t in ui.api.ok('GET',f'/agents/{custom["id"]}/replays?limit=20').get('turns',[]) if str(t['turn_id']) not in baseline]
        execution=ui.api.execution(sc['id'],trigger['message_id'])
        if any(t.get('status')=='completed' and marker in str(t.get('text')) and '933' in str(t.get('text')) for t in child):break
        # A completed super turn can be only the asynchronous handoff receipt.
        # The target Agent must finish independently before its result is checked.
        ui.assert_agent_not_failed(sc,trigger,execution['replies'])
        if child and all(t.get('status') in ('failed','error','cancelled') for t in child):break
        ui.page.wait_for_timeout(1500)
    d.note('super_custom_dispatch',target_agent_id=str(custom['id']),target_conversation_id=str(cc['id']),
           marker=marker,trigger=trigger,custom_new_turns=child,super_execution=execution)
    ui.win.screenshot(path=str(d.artifact_dir/'super-custom-dispatch.png'))
    assert any(t.get('status')=='completed' and marker in str(t.get('text')) and '933' in str(t.get('text')) for t in child), \
        '[BUSINESS] Super instruction did not produce a matching completed turn on the specified custom Agent; see dispatch evidence'
