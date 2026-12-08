"""Read-only navigation probe; does not create business resources."""
import sys,json,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright,expect
from support.settings import Settings
from support.runtime import Runtime
from support.message import MessagePage,MessageAPI
from pages.login_page import LoginPage
class Config:
 def getoption(self,k):return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(k)
class Ledger:
 artifact_dir=Path(__file__).resolve().parents[1]/'runs'/'MESSAGE-UI-20261207'
 def note(self,*a,**kw):pass
ledger=Ledger();ledger.artifact_dir.mkdir(exist_ok=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True);rq=pw.request.new_context();s=Settings(Config());rt=Runtime(s,rq)
 try:
  account=rt.prepare_account(s.folder_account(0));ctx=browser.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block');p=ctx.new_page();p.on('response',rt.capture_response)
  lp=LoginPage(p,rt).open();auth=lp.assert_login(lp.password_login(account),account,open_app=False)
  ui=MessagePage(p,MessageAPI(rt,auth['access_token']),ledger);ui.launch()
  def snap(name):
   text=p.locator('body').aria_snapshot();(ledger.artifact_dir/(name+'.txt')).write_text(s.redactor.clean(text),encoding='utf-8');print(name+'\n'+s.redactor.clean(text)[-20000:],flush=True)
  snap('main')
  ui.navigate('AI 同事');expect(ui.win.get_by_role('button',name='新助手',exact=True)).to_be_visible(timeout=20000);snap('colleagues')
  ui.win.get_by_role('button',name='新助手',exact=True).click();snap('discover')
  p.get_by_role('button',name='自定义助手',exact=True).click();snap('create-form')
  p.get_by_role('dialog').last.get_by_role('button',name='选好了，下一步',exact=True).click();snap('create-details')
  p.get_by_role('dialog').last.get_by_role('button',name='关闭',exact=True).click()
  ui.navigate('自动化');expect(ui.win.get_by_role('textbox',name='搜索任务名称或 ID',exact=True)).to_be_visible(timeout=20000);snap('automation')
  ui.win.get_by_role('button',name='新建任务',exact=True).click();snap('new-automation')
 finally:
  rt.cleanup_since(0);browser.close();rq.dispose()
