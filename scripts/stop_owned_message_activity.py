"""Stop only message-run resources registered in per-case ledgers; preserve evidence."""
import json
import time
from pathlib import Path


def stop_owned_activity(api, run_dirs, output):
    records=[];seen=set()
    for directory in run_dirs:
        for file in Path(directory).glob('*/data.json'):
            try:
                data=json.loads(file.read_text(encoding='utf-8-sig'))
            except (ValueError, OSError) as exc:
                records.append({'ledger':str(file),'kind':'ledger_unreadable','error_type':type(exc).__name__})
                continue
            agents={str(x) for x in data.get('agent_ids',[])}
            for cid in data.get('conversation_ids',[])+data.get('single_conversation_ids',[]):
                cid=str(cid)
                if cid in seen:continue
                seen.add(cid)
                state=api.call('GET',f'/conversations/{cid}/messages?limit=1&mark_read=false')
                if not state.ok:continue
                for turn in (state.data or {}).get('active_turns',[]):
                    if str(turn.get('agent_id')) not in agents:continue
                    response=api.call('POST',f'/conversations/{cid}/agent-reply/cancel',{'message_id':str(turn['message_id']),'agent_id':str(turn['agent_id'])})
                    remaining=True;deadline=time.monotonic()+10
                    while response.ok and time.monotonic()<deadline:
                        check=api.call('GET',f'/conversations/{cid}/messages?limit=1&mark_read=false')
                        remaining=not check.ok or any(x.get('turn_id')==turn.get('turn_id') for x in (check.data or {}).get('active_turns',[]))
                        if not remaining:break
                        time.sleep(.5)
                    records.append({'ledger':str(file),'kind':'agent_turn','conversation_id':cid,'turn_id':turn.get('turn_id'),'cancel_ok':response.ok,'still_active':remaining})
                tasks=api.call('GET',f'/tasks?conversation_id={cid}')
                if tasks.ok:
                    payload=tasks.data
                    items=payload if isinstance(payload,list) else (payload or {}).get('list',(payload or {}).get('items',[]))
                    for task in items:
                        if task.get('status') not in ('running','pending','queued','executing'):continue
                        tid=str(task.get('id') or task.get('task_id'))
                        response=api.call('POST',f'/tasks/{tid}/cancel',{})
                        records.append({'ledger':str(file),'kind':'task','task_id':tid,'cancel_ok':response.ok})
            for mid in data.get('meeting_ids',[]):
                state=api.call('GET',f'/meetings/{mid}')
                if state.ok and state.data.get('status')=='ongoing':
                    response=api.call('POST',f'/meetings/{mid}/end',{})
                    records.append({'ledger':str(file),'kind':'meeting','meeting_id':mid,'end_ok':response.ok})
    Path(output).write_text(api.rt.settings.redactor.clean(json.dumps(records,ensure_ascii=False,indent=2)),encoding='utf-8')
    return records
