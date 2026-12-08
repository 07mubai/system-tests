"""Execute real Agent routing combinations; no mocked Agent responses."""
import json,time
import pytest
from support.message import rows
from support.message_extended import create_agent,wait

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

@pytest.mark.requires_members(2)
@pytest.mark.case('MESSAGE-033')
@pytest.mark.parametrize('count',[1,2],ids=['one-agent','two-agents'])
@pytest.mark.parametrize('mode',['all','mentions','auto'])
@pytest.mark.parametrize('mention',['none','specific','all'])
def test_agent_strategy_matrix(message_clients,message_accounts,message_data,count,mode,mention):
    ui=message_clients[0];agents=[create_agent(ui.api,message_data,i) for i in range(count)]
    ids={str(x['id']) for x in agents};g=message_data.group(message_accounts[1]['account'],agents=ids)
    ui.api.ok('PUT',f'/conversations/{g["id"]}',{'reply_mode':mode,'leader_agent_id':str(agents[0]['id'])})
    assert ui.api.conversation(g['id'])['reply_mode']==mode
    ui.open(g)
    text='请仅回答 11+12 的结果，不调用工具，也不要提及其他人。 '+message_data.name
    if mention=='none':trigger=ui.send(g,text)
    else:
        name='所有人' if mention=='all' else agents[0]['agent_name']
        ui.editor.fill('@');ui.editor.press_sequentially(name)
        candidate=ui.page.get_by_role('tooltip').get_by_role('button').filter(has_text='@所有人' if mention=='all' else name)
        candidate.click();ui.editor.press_sequentially(' '+text);ui.editor.press('Enter')
        trigger=wait(ui,lambda:[m for m in rows(ui.api.messages(g['id'])) if m.get('sender_type')=='user' and text in (m.get('content') or '')],'Routing trigger missing')[0]
    # An explicit mention takes priority over the group's default reply mode.
    expected=ids if mention=='all' or (mention=='none' and mode=='all') else {str(agents[0]['id'])}
    if mode=='mentions' and mention=='none':expected=set()
    deadline=time.monotonic()+(180 if expected else 12)
    replies=[];active=[]
    while time.monotonic()<deadline:
        ui.approve_plan();snapshot=ui.api.messages(g['id']);active=snapshot.get('active_turns',[])
        replies=[m for m in rows(snapshot) if m.get('sender_type')=='agent' and str(m.get('reply_to_message_id'))==str(trigger['message_id'])]
        errors=[m for m in replies if m.get('send_error') or (m.get('timeline') or {}).get('status') in ('failed','error')]
        if errors or not {str(m.get('sender_id')) for m in replies}<=expected:
            message_data.note('agent_strategy_violation',mode=mode,mention=mention,agent_ids=sorted(ids),expected_agent_ids=sorted(expected),trigger=trigger,replies=replies,active_turns=active)
        assert not errors,'[BUSINESS] Agent execution failed; see associated timeline'
        seen={str(m.get('sender_id')) for m in replies}
        assert seen<=expected,'[BUSINESS] Unexpected Agent responded'
        finished=[m for m in replies if m.get('content') and (m.get('timeline') or {}).get('status')=='completed']
        if expected and len({str(m['sender_id']) for m in finished})>=len(expected) and not active:break
        if not expected and (replies or active):raise AssertionError('[BUSINESS] mentions mode woke Agent without any mention')
        ui.page.wait_for_timeout(500)
    message_data.note('agent_strategy',mode=mode,mention=mention,agent_ids=sorted(ids),trigger=trigger,replies=replies,active_turns=active)
    if not expected:
        # A bounded negative check is the acceptance criterion for an unsolicited reply.
        # Follow it with a real @ to prove this Agent and group can actually respond.
        assert not replies and not active,'[BUSINESS] mentions mode responded without any mention'
        ui.editor.fill('@');ui.editor.press_sequentially(agents[0]['agent_name'])
        ui.page.get_by_role('tooltip').get_by_role('button').filter(has_text=agents[0]['agent_name']).click()
        control_text=text+' Mention control'
        ui.editor.press_sequentially(' '+control_text);ui.editor.press('Enter')
        control=wait(ui,lambda:[m for m in rows(ui.api.messages(g['id'])) if m.get('sender_type')=='user' and control_text in (m.get('content') or '')],'Mention control trigger missing')[0]
        control_replies=ui.wait_reply(g,control)
        snapshot=ui.api.messages(g['id'])
        unsolicited=[m for m in rows(snapshot) if m.get('sender_type')=='agent' and str(m.get('reply_to_message_id'))==str(trigger['message_id'])]
        control_responders={str(m.get('sender_id')) for m in rows(snapshot) if m.get('sender_type')=='agent' and str(m.get('reply_to_message_id'))==str(control['message_id'])}
        message_data.note('mentions_only_acceptance',observation_seconds=12,unmentioned_trigger=trigger,unsolicited_replies=unsolicited,mentioned_trigger=control,mentioned_replies=control_replies,responders=sorted(control_responders))
        assert not unsolicited,'[BUSINESS] Agent later replied to the unmentioned message'
        assert control_responders=={str(agents[0]['id'])},'[BUSINESS] Only the explicitly mentioned Agent should reply'
        assert all('23' in str(m.get('content')) for m in control_replies),'[BUSINESS] Mention control reply did not answer requested computation'
        return
    responders={str(m.get('sender_id')) for m in replies if m.get('content') and (m.get('timeline') or {}).get('status')=='completed'}
    if mode=='auto' and mention=='none':assert responders==expected,'[BUSINESS] Auto mode did not select the configured Leader'
    else:assert responders==expected,'[BUSINESS] Expected every selected Agent to complete reply'
    assert not active,'[BUSINESS] Agent strategy still running after deadline'
    assert all('23' in str(m.get('content')) for m in replies if m.get('content')),'[BUSINESS] Agent reply did not answer requested computation'
