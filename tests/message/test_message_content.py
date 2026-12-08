"""Real mentions, reactions, forwarding and attachment preview paths."""
import json,re,time,struct,zlib
from pathlib import Path
import pytest
from playwright.sync_api import expect
from support.message import rows
from support.auth_api import result,require_success

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

def wait_for(ui,probe,description,timeout=20):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        found=probe()
        if found:return found
        ui.page.wait_for_timeout(250)
    raise AssertionError('[BUSINESS] '+description)

def upload_ui(ui,conv,name,content,mime):
    with ui.page.expect_file_chooser() as chooser:
        attach=ui.win.get_by_role('button',name='发送附件',exact=True)
        if attach.is_visible():
            attach.click()
        else:
            # Current group chats moved upload into the Files / Tasks popover.
            ui.open_reference_menu()
            ui.page.get_by_role('menuitem',name='发送附件',exact=True).click()
    chooser.value.set_files({'name':name,'mimeType':mime,'buffer':content})
    ui.win.get_by_role('button',name='搜索聊天记录',exact=True).hover()
    found=wait_for(ui,lambda:[m for m in rows(ui.api.messages(conv['id'])) if any(a.get('file_name')==name for a in m.get('attachments',[]))], 'Uploaded attachment did not persist',40)
    assert len(found)==1,'[BUSINESS] Attachment duplicated'
    m=found[0];attachment=next(x for x in m['attachments'] if x['file_name']==name)
    assert str(attachment['space_id'])==str(conv['space_id'])
    ui.data.note('attachment_persisted',message=m)
    assert ui.api.download(attachment)==content,'[BUSINESS] Persisted attachment bytes differ'
    return m

def png_bytes():
    def chunk(t,d):return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',64,32,8,2,0,0,0))+chunk(b'IDAT',zlib.compress((b'\x00'+b'\x16\x88\xcc'*64)*32))+chunk(b'IEND',b'')

@pytest.mark.case('MESSAGE-015')
@pytest.mark.parametrize('all_members',[False,True],ids=['user','all'])
def test_mentions_persist_and_notify_actual_receiver(pair,message_data,message_accounts,all_members):
    a,b,g=pair
    away=message_data.group(message_accounts[1]['account'],g['name']+'away');b.open(away)
    name='所有人' if all_members else message_accounts[1]['name'];suffix='提醒-'+g['name']
    a.editor.fill('@')
    candidate=a.page.get_by_role('tooltip').get_by_role('button').filter(has_text=('@所有人' if all_members else name))
    expect(candidate).to_have_count(1);candidate.click();a.editor.press_sequentially(' '+suffix);a.editor.press('Enter')
    msgs=wait_for(a,lambda:[m for m in rows(a.api.messages(g['id'])) if suffix in str(m.get('content'))], 'Mention message missing')
    assert len(msgs)==1;msg=msgs[0];mentions=msg.get('mention_user_ids') or []
    if isinstance(mentions,str):mentions=json.loads(mentions)
    wanted='all' if all_members else 'user'
    assert any(isinstance(x,dict) and x.get('type')==wanted and (all_members or str(x.get('id'))==str(message_accounts[1]['account'].user_id)) for x in mentions),'[BUSINESS] Mention object differs from selected target'
    found=wait_for(a,lambda:[n for n in rows(b.api.ok('GET','/notifications?limit=100')) if str((n.get('extra') or {}).get('message_id'))==str(msg['message_id'])], 'Receiver did not get mention notification')
    message_data.note('mention_notification',message=msg,notifications=found)
    a.send(g,'提醒后普通消息 '+g['name'])
    b.open(g);expect(b.main.get_by_text('@'+name,exact=True)).to_be_visible()

@pytest.mark.case('MESSAGE-019')
def test_reaction_add_remove_persist_and_copy_text(pair,message_data):
    a,b,g=pair;text='表情与复制 '+g['name'];m=a.send(g,text)
    a.menu(text,'表情回复')
    with a.page.expect_response(lambda r:'/reactions' in r.url and r.request.method=='PUT') as pending:
        a.page.get_by_role('menu',name='表情回复').get_by_role('button',name='👍',exact=True).first.click()
    require_success(result(pending.value),'UI reaction')
    assert any(x.get('emoji')=='👍' for x in a.api.one(g['id'],text)['reactions'])
    expect(b.main.get_by_role('button',name='👍 切换表情回复',exact=True)).to_be_visible(timeout=15000)
    with a.page.expect_response(lambda r:'/reactions' in r.url and r.request.method=='DELETE') as pending:
        a.main.get_by_role('button',name='👍 切换表情回复',exact=True).click()
    require_success(result(pending.value),'UI reaction remove')
    assert not a.api.one(g['id'],text)['reactions']
    a.page.context.grant_permissions(['clipboard-read','clipboard-write'])
    a.menu(text,'复制')
    copied=wait_for(a,lambda:a.page.evaluate('navigator.clipboard.readText()'), 'Clipboard is empty')
    assert copied==text,'[BUSINESS] Copied message differs'
    message_data.note('clipboard_verified',message_id=m['message_id'])

@pytest.mark.case('MESSAGE-020')
@pytest.mark.parametrize('mode',['single','merge'])
def test_multiselect_forward_targets_content_and_order(pair,message_data,message_accounts,mode):
    a,b,g=pair;target=message_data.group(message_accounts[1]['account'],g['name']+'target')
    texts=['转发第一条 '+g['name'],'转发第二条 '+g['name']]
    originals=[a.send(g,t) for t in texts]
    a.menu(texts[0],'多选')
    a.main.get_by_role('checkbox',name='选择消息',exact=True).last.check()
    a.main.get_by_role('button',name='合并转发' if mode=='merge' else '逐条转发',exact=True).click()
    d=a.page.get_by_role('dialog',name='转发到',exact=True)
    d.get_by_role('textbox',name='搜索会话',exact=True).fill(target['name'])
    d.get_by_role('checkbox',name=target['name'],exact=True).check()
    with a.page.expect_response(lambda r:'/messages/forward' in r.url and r.request.method=='POST') as pending:
        d.get_by_role('button',name='合并转发' if mode=='merge' else re.compile(r'^转\s*发$'),exact=True).click()
    require_success(result(pending.value),'UI forward')
    persisted=rows(b.api.messages(target['id']));b.open(target)
    if mode=='single':
        actual=[x['content'] for x in persisted if x.get('content') in texts]
        assert actual==texts,'[BUSINESS] Forwarded contents/order missing'
        for t in texts:expect(b.main.get_by_text(t,exact=True)).to_be_visible(timeout=15000)
    else:
        merged=[x for x in persisted if x['message_type']=='forward'];assert len(merged)==1
        payload=json.loads(merged[0]['content']);assert [x['text'] for x in payload['items']]==texts
        b.main.get_by_role('button',name=re.compile('聊天记录 2 条')).click()
        dialog=b.page.get_by_role('dialog').last
        for t in texts:expect(dialog).to_contain_text(t)
    message_data.note('forward_verified',mode=mode,source_ids=[m['message_id'] for m in originals],target_id=target['id'])

@pytest.mark.case('MESSAGE-022')
def test_group_attachment_immediate_send_receiver_and_conversation_space(pair,message_data):
    a,b,g=pair;name=message_data.name+'-中文附件.md';content=('# 回归附件\n独立标记 '+message_data.name+'\n实际文件内容。').encode()
    m=upload_ui(a,g,name,content,'text/markdown')
    expect(b.main.get_by_role('button',name=re.compile(re.escape(name)))).to_be_visible(timeout=15000)
    assert b.api.download(m['attachments'][0])==content
    assert any(x['object_key']==m['attachments'][0]['object_key'] for x in a.api.files(g['space_id']))

@pytest.mark.case('MESSAGE-023')
def test_image_preview_transform_download_and_bytes(pair,message_data):
    a,b,g=pair;name=message_data.name+'.png';content=png_bytes()
    upload_ui(a,g,name,content,'image/png')
    img=b.main.get_by_role('img',name=name,exact=True);expect(img).to_be_visible(timeout=15000)
    # Visibility can precede the browser's image decode; retain the exact dimensions.
    expect(img).to_have_js_property('complete',True,timeout=15000)
    expect(img).to_have_js_property('naturalWidth',64,timeout=15000)
    expect(img).to_have_js_property('naturalHeight',32,timeout=15000)
    img.click();preview=b.page.locator('.ds-window[data-app-id="cloud-doc"]').last
    expect(preview.get_by_role('button',name='放大',exact=True)).to_be_visible(timeout=15000)
    for action in ('放大','缩小','实际大小','顺时针旋转','逆时针旋转'):
        preview.get_by_role('button',name=action,exact=True).click()
    with b.page.expect_download() as pending:preview.get_by_role('link',name='下载原文件',exact=True).click()
    download=pending.value;assert download.suggested_filename==name
    path=message_data.artifact_dir/name;download.save_as(path)
    assert path.read_bytes()==content,'[BUSINESS] UI image download differs from original'
    preview.get_by_role('button',name='关闭',exact=True).first.click()

@pytest.mark.case('MESSAGE-024')
def test_both_users_open_nonempty_markdown_attachment(pair,message_data):
    a,b,g=pair;name=message_data.name+'.md';marker='ACTUAL-'+message_data.name
    content=('# 实际附件\n'+marker+'\n中文正文可读。').encode();m=upload_ui(a,g,name,content,'text/markdown')
    for ui in (a,b):
        ui.main.get_by_role('button',name=re.compile(re.escape(name))).click()
        preview=ui.page.locator('.ds-window[data-app-id="cloud-doc"]').last
        expect(preview).to_contain_text(marker,timeout=20000)
        expect(preview).to_contain_text('中文正文可读。')
        preview.get_by_role('button',name='关闭',exact=True).first.click()
    assert a.api.download(m['attachments'][0])==content
