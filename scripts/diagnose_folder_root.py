from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from support.settings import Settings
from support.runtime import Runtime
from support.folder import FolderAPI,FolderPage
from pages.login_page import LoginPage
from playwright.sync_api import sync_playwright,expect
class Config:
 def getoption(self,k):return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(k)
s=Settings(Config());out=Path('runs/group-root-diagnostic');out.mkdir(exist_ok=True)
with sync_playwright() as pw:
 rt=Runtime(s,pw.request.new_context());b=pw.chromium.launch()
 try:
  a=rt.prepare_account(s.folder_account());c=b.new_context(locale='zh-CN');p=c.new_page();p.on('response',rt.capture_response)
  auth=LoginPage(p,rt).open();data=auth.assert_login(auth.password_login(a),a);api=FolderAPI(rt,data['access_token'])
  roots=api.ok('GET','/spaces?limit=100');roots=roots.get('list',[]) if isinstance(roots,dict) else roots
  # Only emit ownership booleans and space metadata, never account identity.
  print('ROOTS',json.dumps([{'id':x['id'],'purpose':x.get('purpose'),'anchor_type':x.get('anchor_type'),'is_owner':str(x.get('owner_id'))==a.user_id,'is_home':str(x['id'])==a.home_space_id,'parent_id':x.get('parent_id')} for x in roots if x.get('purpose')=='root']))
  requests=[]
  p.on('request',lambda r:requests.append(r.url.split('/api/v1/',1)[-1]) if '/api/v1/' in r.url and any(k in r.url for k in ('spaces','productions')) else None)
  p.get_by_role('button',name='文件夹',exact=True).click();ui=FolderPage(p)
  expect(ui.win.get_by_role('button',name='我的文件',exact=True).first).to_be_visible(timeout=30000)
  ui.win.get_by_role('button',name='我的文件',exact=True).first.click()
  expect(ui.win.get_by_role('navigation',name='空间路径')).to_be_visible()
  p.wait_for_timeout(1500)
  (out/'ui.txt').write_text(s.redactor.clean(ui.win.aria_snapshot()),encoding='utf8')
  print('UI_REQUESTS',json.dumps(requests));print('HOME',a.home_space_id)
  root=api.ok('POST','/spaces',{'name':'QAshareinspect','parent_id':a.home_space_id})
  try:
   ui.reload();expect(ui.card('QAshareinspect')).to_be_visible(timeout=30000)
   ui.card('QAshareinspect').click(button='right')
   p.get_by_role('menuitem',name='分享...',exact=True).hover()
   p.get_by_role('menuitem',name='组',exact=True).click()
   expect(p.get_by_role('dialog')).to_be_visible()
   (out/'share.txt').write_text(s.redactor.clean(p.get_by_role('dialog').aria_snapshot()),encoding='utf8')
   p.get_by_role('dialog').get_by_role('combobox').click()
   (out/'options.txt').write_text(s.redactor.clean(p.locator('body').aria_snapshot()),encoding='utf8')
  finally:
   api.ok('DELETE',f"/spaces/{root['id']}");api.ok('DELETE',f"/spaces/{root['id']}/purge")

 finally:
  print('SESSIONS',rt.cleanup_since(0));b.close()
