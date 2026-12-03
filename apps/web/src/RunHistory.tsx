import {useEffect,useRef,useState} from 'react';
import {api,type RunHistory as History,type RunHistoryEventPage} from './api';
import {formatModelAmount} from './budgetAmounts';
import {readContextVersion} from './pendingReads';

export default function RunHistory({workspaceId,conversationId,turnId,currentRunId}:{
  workspaceId:string;conversationId:string;turnId:string;currentRunId:string;
}) {
  const [history,setHistory]=useState<History|null>(null);
  const [selected,setSelected]=useState('');
  const [page,setPage]=useState<RunHistoryEventPage|null>(null);
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const generation=useRef(0);
  useEffect(()=>{
    const clear=()=>{generation.current++;setHistory(null);setSelected('');setPage(null);setBusy(false);setError('');};
    clear();
    window.addEventListener('agentic_company:permissions-refresh',clear);
    window.addEventListener('agentic_company:session-expired',clear);
    return()=>{generation.current++;window.removeEventListener('agentic_company:permissions-refresh',clear);window.removeEventListener('agentic_company:session-expired',clear);};
  },[workspaceId,conversationId,turnId,currentRunId]);
  async function load(){
    const ticket=++generation.current, context=readContextVersion();
    setBusy(true);setError('');setHistory(null);setSelected('');setPage(null);
    try {
      const next=await api.conversationRunHistory(workspaceId,conversationId,turnId);
      if(ticket!==generation.current||context!==readContextVersion())return;
      if(next.current_run_id!==currentRunId){setError('Current Run changed. Refresh Run details first.');return;}
      setHistory(next);
    } catch {if(ticket===generation.current&&context===readContextVersion())setError('Run history is unavailable with current access.');}
    finally{if(ticket===generation.current)setBusy(false);}
  }
  async function events(id:string,after?:number){
    const ticket=++generation.current, context=readContextVersion();
    setBusy(true);setError('');setSelected(id);setPage(null);
    try {
      const next=await api.conversationRunHistoryEvents(workspaceId,conversationId,turnId,id,after);
      if(ticket===generation.current&&context===readContextVersion()){
        if(next.run_id!==id)throw new Error('Run changed');
        setPage(next);
      }
    } catch {if(ticket===generation.current&&context===readContextVersion()){setHistory(null);setError('Recorded events unavailable. Refresh Run history.');}}
    finally{if(ticket===generation.current)setBusy(false);}
  }
  return <section aria-label="Recorded Run attempts">
    <h4>Recorded attempts</h4>
    <p>Inspect the current Run and paused predecessors. This read-only history never repeats a provider call, restores a grant or authorizes another execution.</p>
    <button type="button" disabled={busy} onClick={()=>void load()}>{history?'Refresh recorded attempts':'Load recorded attempts'}</button>
    {busy&&<p role="status">Reading recorded history…</p>}{error&&<p role="alert">{error}</p>}
    {history&&<ol>{history.attempts.map(run=><li key={run.id}>
      <strong>{run.id===currentRunId?'Current Run':'Previous Run'} · {run.state}</strong>
      <p dir="ltr"><code>{run.id}</code> · v{run.version}</p>
      <p>{run.input_tokens_used??'Unknown'} input / {run.output_tokens_used??'unknown'} output tokens</p>
      {run.reservation&&<p>Reservation {run.reservation.state}: {formatModelAmount(run.reservation.reserved_microcredits??run.reservation.reserved_microusd,run.reservation.currency)}.
        Actual: {formatModelAmount(run.reservation.actual_microcredits??run.reservation.actual_microusd,run.reservation.currency)}.</p>}
      <details><summary>Recorded configuration and checkpoint</summary>
        <p>Configuration digest: <code dir="ltr">{run.configuration_sha256}</code></p>
        <p>Price revision: <code dir="ltr">{run.price_revision_id??'Not recorded'}</code></p>
        <p>Capacity revision: <code dir="ltr">{run.capacity_revision_id??'Not recorded'}</code></p>
        {run.resume_checkpoint_sha256&&<p>Continuation digest: <code dir="ltr">{run.resume_checkpoint_sha256}</code></p>}
        <ol>{run.model_calls.map(call=><li key={call.sequence}>Call {call.sequence}: {call.state}
          {call.state==='recorded'&&<> · {call.input_tokens} input / {call.output_tokens} output tokens</>}</li>)}</ol>
      </details>
      <button type="button" disabled={busy} onClick={()=>void events(run.id)}>Read state events</button>
      {selected===run.id&&page&&<div>
        {!page.history_complete&&<p>Initial event was not recorded. No missing history has been reconstructed.</p>}
        {page.items.length?<ol>{page.items.map(event=><li key={event.cursor}>{event.state} · v{event.run_version} · <time dateTime={event.occurred_at}>{new Date(event.occurred_at).toLocaleString()}</time>{event.reason&&<> · {event.reason}</>}</li>)}</ol>:<p>No events in this page.</p>}
        {page.next_cursor!==null&&<button type="button" disabled={busy} onClick={()=>void events(run.id,page.next_cursor!)}>Next events</button>}
      </div>}
    </li>)}</ol>}
  </section>;
}
