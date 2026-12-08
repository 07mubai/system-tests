"""Browser-driver diagnosis only; never counted as product acceptance."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright,expect
out=Path(__file__).resolve().parents[1]/'runs/local-driver-probe';out.mkdir(exist_ok=True)
fixture=out/'real.txt';fixture.write_text('REAL DISK CONTENT',encoding='utf8')
with sync_playwright() as pw:
 b=pw.chromium.launch();p=b.new_page()
 p.route('http://localhost/probe',lambda route:route.fulfill(content_type='text/html',body="""<button id=choose>Choose directory</button><pre id=result>waiting</pre><script>choose.onclick=async()=>{try{const d=await showDirectoryPicker({mode:'readwrite'});result.textContent=d.name}catch(e){result.textContent=JSON.stringify({name:e.name,message:e.message})}}</script>"""))
 p.goto('http://localhost/probe');cdp=p.context.new_cdp_session(p);events=[]
 cdp.send('Page.enable',{'enableFileChooserOpenedEvent':True});cdp.send('Page.setInterceptFileChooserDialog',{'enabled':True})
 cdp.on('Page.fileChooserOpened',lambda event:events.append(event));p.get_by_role('button',name='Choose directory').click()
 expect(p.locator('#result')).to_contain_text('AbortError')
 evidence={'purpose':'driver diagnosis, not a product test','browser':b.version,'native_events':events,'picker_result':json.loads(p.locator('#result').inner_text()),'fixture':str(fixture),'path_binding_available':any('backendNodeId' in e for e in events),'real_app_read_verified':False}
 (out/'probe.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf8')
 print(json.dumps(evidence,ensure_ascii=False));b.close()
