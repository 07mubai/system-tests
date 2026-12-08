"""Create through the real menu, edit using keyboard, save and reopen persisted documents."""
import re,time,zipfile,io
import pytest
from playwright.sync_api import expect
pytestmark=[pytest.mark.folder,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]
KINDS={'txt':'文本文档（.txt）','md':'Markdown（.md）','docx':'Word 文档（.docx）','xlsx':'电子表格（.xlsx）','pptx':'演示文稿（.pptx）','hydoc':'合议文档（.hydoc）'}

def editor(ui):return ui.page.locator('.ds-window[data-app-id="cloud-doc"]').last

def create(ui,ext):
    ui.win.get_by_role('main').click(button='right',position={'x':8,'y':8})
    submenu=ui.page.get_by_role('menuitem',name='新建文档',exact=True)
    submenu.focus()
    submenu.press('ArrowRight')
    expect(ui.page.get_by_role('menuitem',name=KINDS[ext],exact=True)).to_be_visible()
    ui.page.get_by_role('menuitem',name=KINDS[ext],exact=True).click()
    w=editor(ui);expect(w).to_be_visible(timeout=30000);return w

def type_content(ui,w,ext,text):
    p=ui.page
    if ext=='txt':
        box=w.locator('.monaco-editor');expect(box).to_be_visible(timeout=60000)
        box.click();p.keyboard.press('Control+Home');p.keyboard.insert_text(text)
    elif ext in ('md','hydoc'):
        if ext=='hydoc':
            w.get_by_role('button',name='空白文档 从空白页开始自由撰写',exact=True).click()
        box=w.locator('[contenteditable="true"]').first
        expect(box).to_be_visible(timeout=60000);box.click();p.keyboard.insert_text(text)
    else:
        # OnlyOffice renders into a real iframe/canvas; inspect readiness before keyboard input.
        frame=w.locator('iframe').first
        expect(frame).to_be_visible(timeout=60000)
        fr=frame.content_frame
        expect(fr.get_by_role('tab',name='开始',exact=True)).to_be_visible(timeout=90000)
        expect(fr.locator('.asc-loadmask').first).not_to_be_visible(timeout=90000)
        if ext=='pptx':
            fr.get_by_role('button',name='添加幻灯片',exact=True).click()
            tip=fr.get_by_text('知道了',exact=True)
            if tip.is_visible():tip.click()
            chrome_tab=w.get_by_role('tab',name='插入',exact=True)
            if chrome_tab.count():
                chrome_tab.click()
            else:
                fr.get_by_role('tab',name='插入',exact=True).click()
            fr.get_by_role('button',name='文本框',exact=True).click()
            fr.get_by_role('tabpanel',name='插入',exact=True).get_by_text('插入水平文本框',exact=True).click()
        target={'docx':'#id_viewer_overlay','xlsx':'#ws-canvas-graphic-overlay','pptx':'#id_viewer_overlay'}[ext]
        canvas=fr.locator(target).first
        expect(canvas).to_be_visible(timeout=60000);canvas.click(position={'x':120,'y':230} if ext=='pptx' else {'x':90,'y':40})
        p.keyboard.insert_text(text)
        if ext=='xlsx':p.keyboard.press('Enter')
        if ext=='pptx':p.keyboard.press('Escape')

def persist(d,ui,w,name):
    w.get_by_role('button',name=re.compile(r'^保存(?: Ctrl\+S)?$')).click()
    dialog=ui.page.get_by_role('dialog',name='保存',exact=True)
    expect(dialog.get_by_role('button',name='保 存',exact=True)).to_be_enabled(timeout=30000)
    dialog.get_by_role('textbox',name='存储为').fill(name)
    dialog.get_by_role('button',name='保 存',exact=True).click()
    expect(dialog).not_to_be_visible(timeout=60000)
    end=time.monotonic()+30
    while time.monotonic()<end:
        files=d.api.files(d.root)
        if files:break
        ui.page.wait_for_timeout(300)
    d.productions.extend(str(f['production_id']) for f in files);d.persist()
    assert len(files)==1,'[PRODUCT] First save did not create exactly one file'
    assert files[0]['file_name']==name,'[PRODUCT] New document filename mismatch'
    return files[0]

def open_cloud(ui,name):
    ui.menu(name,'打开方式');ui.page.get_by_role('menuitem',name='云文档',exact=True).click()
    w=editor(ui);expect(w).to_be_visible(timeout=30000);return w

@pytest.mark.case('FOLDER-004')
@pytest.mark.parametrize('ext',list(KINDS))
def test_create_edit_first_save_and_reopen(case_data,folder_ui,ext):
    d=case_data;ui=folder_ui;text='Regression '+d.name+' concrete saved content'
    w=create(ui,ext);assert not d.api.files(d.root),'[PRODUCT] File created before first save'
    type_content(ui,w,ext,text)
    f=persist(d,ui,w,'new-document.'+ext)
    payload=d.api.download(f)
    if ext in ('txt','md','hydoc'):assert text in payload.decode('utf-8'),'[PRODUCT] Saved document lost edited content'
    else:
        assert zipfile.is_zipfile(io.BytesIO(payload)),'[PRODUCT] Office output is not valid OOXML'
        z=zipfile.ZipFile(io.BytesIO(payload));xml=''.join(z.read(n).decode('utf-8',errors='ignore') for n in z.namelist() if n.endswith('.xml'))
        assert text in xml,'[PRODUCT] Office saved output lost edited content'
    w.get_by_role('button',name='关闭',exact=True).click()
    dialog=ui.page.get_by_role('dialog',name='有未保存的更改',exact=True)
    if dialog.is_visible():
        d.note('close_confirmation_after_verified_save',extension=ext)
        dialog.get_by_role('button',name='放弃更改',exact=True).click()
    expect(w).not_to_be_visible();ui.reload()
    expect(ui.card(f['file_name'])).to_be_visible();w=open_cloud(ui,f['file_name'])
    if ext=='txt':expect(w.locator('.view-lines')).to_contain_text(text,timeout=60000)
    elif ext in ('md','hydoc'):expect(w.locator('[contenteditable="true"]').first).to_contain_text(text,timeout=60000)
    else:expect(w.locator('iframe').first).to_be_visible(timeout=60000)
    d.note('document_roundtrip',extension=ext,production_id=f['production_id'],download_bytes=len(payload))

@pytest.mark.case('FOLDER-013')
def test_markdown_preview_contains_body(case_data,folder_ui):
    d=case_data;ui=folder_ui;f=d.upload('preview.md',('# Preview '+d.name+'\nSpecific readable preview content.').encode());ui.reload()
    w=open_cloud(ui,'preview.md')
    toggle=w.get_by_role('button',name='切换到预览',exact=True);expect(toggle).to_be_enabled(timeout=60000);toggle.click()
    expect(w).to_contain_text('Specific readable preview content.',timeout=30000)
    d.note('preview_read',production_id=f['production_id'])

@pytest.mark.case('FOLDER-014')
def test_existing_text_edit_save_download(case_data,folder_ui):
    d=case_data;ui=folder_ui;f=d.upload('edit.txt',b'Original text');ui.reload();w=open_cloud(ui,'edit.txt')
    box=w.locator('.monaco-editor');expect(box).to_be_visible(timeout=60000);box.click();ui.page.keyboard.press('Control+A');ui.page.keyboard.insert_text('Persisted edit '+d.name)
    with ui.page.expect_response(lambda r:'/productions/' in r.url and r.request.method in ('PATCH','PUT','POST'),timeout=60000):
        w.get_by_role('button',name=re.compile(r'^保存(?: Ctrl\+S)?$')).click()
    end=time.monotonic()+30
    while time.monotonic()<end:
        current=d.api.files(d.root)[0];payload=d.api.download(current)
        if ('Persisted edit '+d.name).encode() in payload:break
        ui.page.wait_for_timeout(500)
    assert payload==('Persisted edit '+d.name).encode(),'[PRODUCT] Existing edit did not persist'
    assert str(current['production_id'])==str(f['production_id']),'[PRODUCT] Editing unexpectedly created a different file'
    d.note('edit_download_verified',production_id=f['production_id'],bytes=len(payload))
