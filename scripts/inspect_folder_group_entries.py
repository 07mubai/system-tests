from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from support.settings import Settings
from support.runtime import Runtime
from pages.login_page import LoginPage
from playwright.sync_api import sync_playwright,expect
class Config:
 def getoption(self,k):return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(k)
s=Settings(Config());out=Path('runs/group-entry-inspect');out.mkdir(exist_ok=True)
with sync_playwright() as pw:
 req=pw.request.new_context();rt=Runtime(s,req);b=pw.chromium.launch()
 try:
  account=rt.prepare_account(s.folder_account());c=b.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block');p=c.new_page();p.on('response',rt.capture_response)
  lp=LoginPage(p,rt).open();lp.assert_login(lp.password_login(account),account)
  for app in ['消息','项目']:
   p.get_by_role('button',name=app,exact=True).click()
   w=p.locator('.ds-window[data-app-id="'+('message' if app=='消息' else 'project')+'"]').last
   expect(w).to_be_visible();p.wait_for_timeout(1200)
   if app=='消息':
    w.get_by_role('button',name='创建',exact=True).click()
    (out/'message-create.txt').write_text(s.redactor.clean(p.get_by_role('menu').aria_snapshot()),encoding='utf8')
    p.get_by_role('menuitem',name='创建群组',exact=True).click()
   else:w.get_by_role('button',name='新建项目',exact=True).first.click()
   p.wait_for_timeout(400)
   (out/(app+'-dialog.txt')).write_text(s.redactor.clean(p.get_by_role('dialog').aria_snapshot()),encoding='utf8')
   p.get_by_role('dialog').get_by_role('button',name=__import__('re').compile(r'取\s*消|关\s*闭')).click()
  print('owner_alias',account.alias,'role',account.role,'saved',str(out))
 finally:
  print('session_cleanup',rt.cleanup_since(0));b.close();req.dispose()
