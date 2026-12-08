import sys,json,re,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright,expect
from support.settings import Settings
from support.runtime import Runtime
from pages.login_page import LoginPage
from support.folder import FolderAPI
from support.onboarding import install_tour_skipper
class Config:
 def getoption(self,key): return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(key)
s=Settings(Config());pw=sync_playwright().start();browser=pw.chromium.launch(headless=False)
rq=pw.request.new_context();rt=Runtime(s,rq);a=rt.prepare_account(s.folder_account(0))
ctx=browser.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block');p=ctx.new_page();p.on('response',rt.capture_response)
lp=LoginPage(p,rt).open();auth=lp.assert_login(lp.password_login(a),a);api=FolderAPI(rt,auth['access_token']);install_tour_skipper(p)
p.get_by_role('button',name='消息',exact=True).click();w=p.locator('.ds-window[data-app-id="message"]').last
out=Path(r'C:\python\pytest-auto-sys\runs\message-discovery');out.mkdir(exist_ok=True)
def snap(name='snapshot'):
 text='\n'.join(e.aria_snapshot() for e in p.locator('.ds-window').all())+'\n'+'\n'.join(e.aria_snapshot() for e in p.get_by_role('dialog').all())
 (out/(name+'.txt')).write_text(s.redactor.clean(text),encoding='utf-8');print(s.redactor.clean(text)[:20000])
def safe(data): print(s.redactor.clean(json.dumps(data,ensure_ascii=False,indent=2)))
print('READY');snap()
