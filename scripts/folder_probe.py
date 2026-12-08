"""Read-only browser exploration; credentials remain in memory."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright,expect
from support.settings import Settings
from support.runtime import Runtime
from pages.login_page import LoginPage
class C:
 def getoption(self,k): return {'target_url':'https://os-beta.zleap.com/','stage':'pre_release'}.get(k)
s=Settings(C())
with sync_playwright() as pw:
 b=pw.chromium.launch()
 ctx=b.new_context(locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block')
 req=pw.request.new_context(); rt=Runtime(s,req)
 account=rt.prepare_account(s.accounts[0]); p=ctx.new_page();p.on('response',rt.capture_response)
 lp=LoginPage(p,rt).open();data=lp.assert_login(lp.password_login(account),account)
 print('READY',flush=True)
 try:
  for line in sys.stdin:
   try:
    c=json.loads(line)
    if c['op']=='snapshot': out=p.locator('.ds-window[data-app-id="space"]').last.aria_snapshot()
    elif c['op']=='all': out=p.locator('body').aria_snapshot()
    elif c['op']=='code':
     out=None;exec(c['code'])
    elif c['op']=='eval': out=p.evaluate(c['js'])
    elif c['op']=='api':
     r=rt.api.call(c.get('method','GET'),c['path'],data['access_token'],c.get('body'));out={'status':r.status,**r.payload}
    elif c['op']=='click': p.get_by_text(c['text'],exact=True).last.click();out='clicked'
    elif c['op']=='close': break
    print(s.redactor.clean(json.dumps(out,ensure_ascii=False)),flush=True)
   except Exception as e: print(s.redactor.clean(str(e)),flush=True)
 finally:
  rt.cleanup_since(0);ctx.close();b.close();req.dispose()
