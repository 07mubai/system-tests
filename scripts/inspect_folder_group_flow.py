from pathlib import Path
import sys,re,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from support.settings import Settings
from support.runtime import Runtime
from support.folder import FolderAPI,CaseData,FolderPage
from support.auth_api import require_success,result
from pages.login_page import LoginPage
from playwright.sync_api import sync_playwright,expect
class Config:
 def getoption(self,k):return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(k)
s=Settings(Config());out=Path('runs/group-flow-inspect-next');out.mkdir(exist_ok=True)
with sync_playwright() as pw:
 req=pw.request.new_context();rt=Runtime(s,req);b=pw.chromium.launch();d=None
 def snap(p,name,loc):
  (out/(name+'.txt')).write_text(s.redactor.clean(loc.aria_snapshot()),encoding='utf8')
 try:
  account=rt.prepare_account(s.folder_account());receiver=rt.prepare_account(s.folder_account(1));c=b.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block');p=c.new_page();p.set_default_timeout(12000);p.on('response',rt.capture_response)
  lp=LoginPage(p,rt).open();auth=lp.assert_login(lp.password_login(account),account);api=FolderAPI(rt,auth['access_token'])
  roots=api.ok('GET','/spaces?limit=100');home=next(x for x in (roots.get('list',[]) if isinstance(roots,dict) else roots) if x.get('purpose')=='root' and x.get('anchor_type')=='account');root=api.ok('POST','/spaces',{'name':'QAgroupflowinspect','parent_id':home['id']});d=CaseData(api,root['id'],'QAgroupflowinspect',out);d.persist()
  project=api.ok('POST','/projects',{'project_name':'QAgroupflowinspect','project_desc':'temporary group receiver fixture','git_from':'manual'});d.projects.append(str(project['id']));d.groups.append(str(project['group_id']));d.persist()
  p.get_by_role('button',name='项目',exact=True).click();w=p.locator('.ds-window[data-app-id="project"]').last
  expect(w.get_by_text('QAgroupflowinspect',exact=True).first).to_be_visible(timeout=30000)
  snap(p,'project-center',w);w.get_by_text('QAgroupflowinspect',exact=True).first.click();snap(p,'project-open',w)
  if w.get_by_role('button',name='环境',exact=True).count():w.get_by_role('button',name='环境',exact=True).click()
  elif w.get_by_text('环境',exact=True).count():w.get_by_text('环境',exact=True).click()
  snap(p,'project-environment',w)
  if w.get_by_role('tab',name='成员',exact=True).count():w.get_by_role('tab',name='成员',exact=True).click()
  else:w.get_by_text('成员',exact=True).click()
  snap(p,'project-members',w)
  w.get_by_role('button',name=re.compile('邀请|添加')).click();snap(p,'project-invite',p.get_by_role('dialog'))
  p.get_by_role('dialog').get_by_role('combobox').first.click();snap(p,'project-candidates',w)
  candidates=api.ok('GET','/candidates?page=1&page_size=100')['list']
  candidate=next(x for x in candidates if str(x['target_id'])==receiver.user_id and x['target_type']=='user')
  label=candidate.get('alias_name') or candidate.get('nickname') or candidate.get('username')
  dialog=p.get_by_role('dialog',name='邀请成员');dialog.get_by_role('combobox').first.fill(label)
  p.locator('.ant-select-item-option').filter(has=p.get_by_text(label,exact=True)).click()
  with p.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/members')) as rr:
   dialog.get_by_role('button',name=re.compile(r'^邀\s*请$')).click()
  require_success(result(rr.value),'project UI add member');expect(dialog).not_to_be_visible();snap(p,'project-member-added',w)
  w.get_by_role('button',name='关闭',exact=True).click()
  p.get_by_role('button',name='消息',exact=True).click();msg=p.locator('.ds-window[data-app-id="message"]').last
  msg.get_by_role('button',name='创建',exact=True).click();p.get_by_role('menuitem',name='创建群组',exact=True).click()
  dialog=p.get_by_role('dialog',name='创建群组');dialog.get_by_role('textbox',name='群名字').fill('QAgroupmessageinspect')
  dialog.get_by_role('combobox',name='搜索姓名').fill(label)
  dialog.get_by_role('option').filter(has_text=label).click()
  with p.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/conversations')) as rr:
   dialog.get_by_role('button',name=re.compile(r'^创\s*建$')).click()
  conv=require_success(result(rr.value),'message UI create group');d.conversations.append(str(conv['id']));d.persist()
  sp=api.ok('GET',f"/spaces/{conv['space_id']}");d.spaces.append(str(sp['id']));d.groups.append(str(sp['group_id']));d.persist();snap(p,'message-created',msg)
  msg.get_by_role('button',name='关闭',exact=True).click()
  p.get_by_role('button',name='文件夹',exact=True).click();ui=FolderPage(p)
  ui.reload()
  search=ui.win.get_by_role('textbox',name=re.compile(r'^搜索(?:文件|空间)内容$'));search.fill(d.name);expect(ui.card(d.name)).to_be_visible(timeout=30000)
  ui.card(d.name).click(button='right');snap(p,'folder-menu',p.get_by_role('menu'))
  p.get_by_role('menuitem',name=re.compile('分享')).hover();snap(p,'folder-share-menu',p.get_by_role('menu').last)
  p.get_by_role('menuitem',name=re.compile('组')).last.click();snap(p,'share-dialog',p.get_by_role('dialog'))
 except Exception as e:
  print(s.redactor.clean(type(e).__name__+': '+str(e)))
  if 'p' in locals():snap(p,'last',p.locator('.ds-window').last)
 finally:
  if d:
   try:d.cleanup(False)
   except Exception as e:print('business_cleanup',s.redactor.clean(str(e)))
  print('session_cleanup',rt.cleanup_since(0));b.close();req.dispose()
