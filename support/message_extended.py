"""Evidence helpers for the expanded Message regression matrix."""
import json,time
from support.message import MessagePage,rows
from playwright.sync_api import expect

def wait(ui,probe,description,seconds=20):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        value=probe()
        if value:return value
        ui.page.wait_for_timeout(200)
    raise AssertionError('[BUSINESS] '+description)

def watch_events(page):
    events=[]
    def unpack(value):
        if isinstance(value,list):
            for child in value:unpack(child)
        elif isinstance(value,dict):
            event=value.get('event') or value.get('type') or value.get('event_type')
            if isinstance(event,str) and event in ('read_receipt.updated','conversation.member_changed'):
                events.append({'event':event,'data':value.get('data') or value.get('payload') or {}})
            for child in value.values():
                if isinstance(child,(dict,list)):unpack(child)
    def frame(payload):
        try:unpack(json.loads(payload))
        except (ValueError,TypeError,UnicodeDecodeError):pass
    page.on('websocket',lambda ws:ws.on('framereceived',frame))
    return events

def event_matches(events,name,cid,**wanted):
    return [e for e in events if e['event']==name and str(e['data'].get('conversation_id'))==str(cid) and all(str(e['data'].get(k))==str(v) for k,v in wanted.items())]

def open_client(browser,entry,ledger):
    ctx=browser.new_context(storage_state=entry['state'],locale='zh-CN',viewport={'width':1440,'height':960},service_workers='block',reduced_motion='reduce')
    page=ctx.new_page();page.set_default_timeout(10000);page.set_default_navigation_timeout(30000)
    page.on('response',entry['api'].rt.capture_response)
    events=watch_events(page)
    ui=MessagePage(page,entry['api'],ledger)
    try:
        page.goto(entry['api'].rt.settings.base_url,wait_until='domcontentloaded');ui.launch()
        return ctx,ui,events
    except Exception:
        ui.capture_startup('extra-client')
        ctx.close()
        raise

def own_single(ui,ledger,uid):
    # Preserve existing human conversations and their history.
    existing=[c for c in rows(ui.api.ok('GET','/conversations')) if c.get('conversation_type')=='single' and str(c.get('peer_id') or c.get('peer_user_id'))==str(uid)]
    if existing:return existing[0],False
    before={str(c['id']) for c in rows(ui.api.ok('GET','/conversations'))}
    conv=ui.api.ok('POST','/conversations',{'conversation_type':'single','member_type':'user','member_id':str(uid)})
    created=str(conv['id']) not in before
    if created:
        cid=str(conv['id']);sid=str(conv['space_id']);ledger.singles.append(cid);ledger.single_spaces[cid]=sid;ledger.spaces.append(sid);ledger.persist()
    return conv,created

def create_agent(api,ledger,index=0):
    agent=api.ok('POST','/agents',{'agent_name':ledger.name+'AI'+str(index),'agent_desc':'测试专用助手。只回答用户要求的数字结果，不调用工具，不委派任务。'})
    ledger.agents.append(str(agent['id']))
    if agent.get('home_space_id'):
        sid=str(agent['home_space_id'])
        ledger.spaces.append(sid)
        ledger.managed_space_ids.add(sid)
    ledger.persist();return agent
