import { useEffect, useRef, useState } from 'react';
import {api,type OrgAgent,type RoutineDefinition,type RoutineEvent,type RoutineRecord} from './api';
import {useAccess} from './Access';
import {readContextVersion} from './pendingReads';
import {UiPanel,UiButton} from './ui/Primitives';
import './ResourceHistory.css';

function requestId(){const b=crypto.getRandomValues(new Uint8Array(16));b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128;const s=Array.from(b,n=>n.toString(16).padStart(2,'0')).join('');return [s.slice(0,8),s.slice(8,12),s.slice(12,16),s.slice(16,20),s.slice(20)].join('-');}
function initial():RoutineDefinition {
  return {title:'',objective:'',output_contract:'',agent_id:'',model_preset:'default',
    schedule:{cadence:'daily',zone:'UTC',start_on:new Date().toISOString().slice(0,10),local_time:'09:00',weekday:null},
    input_tokens:1024,output_tokens:512,budget_unit:'USD',per_occurrence_limit:10000,aggregate_limit:100000,max_occurrences:10,confirm_workspace_visibility:true};
}
export default function RoutinePanel({workspaceId,archived}:{workspaceId:string;archived:boolean}){
  const access=useAccess();
  if(!access)return null;
  return <Routines key={workspaceId+':'+access.role+':'+access.mode} workspaceId={workspaceId} edit={access.edit&&!archived} review={access.review&&!archived} local={access.mode==='local'}/>;
}
function Routines({workspaceId,edit,review,local}:{workspaceId:string;edit:boolean;review:boolean;local:boolean}){
  const [rows,setRows]=useState<RoutineRecord[]>([]),[next,setNext]=useState<string|null>(null),[agents,setAgents]=useState<OrgAgent[]>([]);
  const [selected,setSelected]=useState<RoutineRecord|null>(null),[events,setEvents]=useState<RoutineEvent[]>([]),[moreEvents,setMoreEvents]=useState<number|null>(null);
  const [historical,setHistorical]=useState<{version:number;definition:RoutineDefinition;pins:Record<string,unknown>;content_sha256:string}|null>(null);
  const [draft,setDraft]=useState<RoutineDefinition>(initial),[formMode,setFormMode]=useState<'new'|'revise'|null>(null),[visible,setVisible]=useState(false),[note,setNote]=useState('');
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
  const seq=useRef(0),locked=useRef(false);
  function clear(){seq.current++;locked.current=false;setRows([]);setNext(null);setAgents([]);setSelected(null);setEvents([]);setMoreEvents(null);setHistorical(null);setDraft(initial());setFormMode(null);setVisible(false);setNote('');setBusy(false);setError('');setNotice('');}
  async function act(fn:(live:()=>boolean)=>Promise<void>,mutation=false){if(locked.current)return;locked.current=true;const ticket=++seq.current,ctx=readContextVersion(),live=()=>seq.current===ticket&&ctx===readContextVersion();setBusy(true);setError('');setNotice('');try{await fn(live);}catch(e){if(live())setError((e instanceof Error?e.message:'Request failed')+(mutation?' — Refresh before resubmitting.':''));}finally{if(live()){locked.current=false;setBusy(false);}}}
  async function refresh(live:()=>boolean){const [page,a]=await Promise.all([api.routines(workspaceId),edit?api.orgAgents(workspaceId):Promise.resolve([])]);if(live()){setRows(page.items);setNext(page.next_before);setAgents(a);setSelected(null);setEvents([]);setMoreEvents(null);setHistorical(null);setNote('');}}
  async function inspect(id:string,live:()=>boolean){const [r,p]=await Promise.all([api.routine(workspaceId,id),api.routineEvents(workspaceId,id)]);if(live()){setSelected(r);setEvents(p.items);setMoreEvents(p.next_before);setHistorical(null);setNote('');setFormMode(null);}}
  useEffect(()=>{clear();void act(refresh);const invalidate=()=>clear();window.addEventListener('agentic_company:permissions-refresh',invalidate);window.addEventListener('agentic_company:session-expired',invalidate);return()=>{seq.current++;window.removeEventListener('agentic_company:permissions-refresh',invalidate);window.removeEventListener('agentic_company:session-expired',invalidate);};},[workspaceId,edit,review]);
  function patch<K extends keyof RoutineDefinition>(key:K,value:RoutineDefinition[K]){setDraft(old=>({...old,[key]:value}));}
  function schedule(p:Partial<RoutineDefinition['schedule']>){setDraft(old=>({...old,schedule:{...old.schedule,...p}}));}
  function bind(r:RoutineRecord){return {request_id:requestId(),expected_generation:r.generation,expected_version_sha256:r.version_sha256};}
  function submit(){if(!visible||!edit||!formMode)return;const d={...draft,confirm_workspace_visibility:true as const};void act(async live=>{const event=formMode==='revise'&&selected?await api.routineRevise(workspaceId,selected.id,{...bind(selected),definition:d}):await api.routineCreate(workspaceId,{request_id:requestId(),definition:d});if(live()){setFormMode(null);setVisible(false);await refresh(live);if(live())await inspect(event.routine_id,live);if(live())setNotice('Immutable routine version recorded. Nothing has been scheduled or executed.');}},true);}
  function decision(kind:'accepted'|'changes_required'|'pause'|'archive'){const r=selected;if(!r)return;void act(async live=>{if(kind==='accepted'||kind==='changes_required')await api.routineReview(workspaceId,r.id,{...bind(r),decision:kind,note});else await api.routineTransition(workspaceId,r.id,kind,{...bind(r),note});if(live()){await refresh(live);if(live())await inspect(r.id,live);if(live())setNotice('Routine decision recorded. No occurrence was dispatched.');}},true);}
  const numFields=[['input_tokens','Input token ceiling',1,10000000],['output_tokens','Output token ceiling',1,10000000],['per_occurrence_limit','Per-occurrence limit (millionths)',1,1000000000000],['aggregate_limit','Aggregate limit (millionths)',1,1000000000000],['max_occurrences','Maximum occurrences',1,366]] as const;
  return <UiPanel className="resource-history"><h3>Routines</h3><p>Prepare and review bounded native recurring-work templates. Scheduler admission and actual occurrences are not enabled. Existing Goal check-ins are separate.</p>
    <UiButton disabled={busy} onClick={()=>void act(refresh)}>Refresh</UiButton>
    {edit&&<UiButton disabled={busy} onClick={()=>{setDraft(initial());setFormMode('new');setVisible(false);setSelected(null);}}>New draft</UiButton>}
    {busy&&<p role="status">Working…</p>}{error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
    <ul className="resource-history-list">{rows.map(r=><li key={r.id}>{r.title} · v{r.latest_version} · {r.state}<UiButton disabled={busy} onClick={()=>void act(live=>inspect(r.id,live))}>Inspect</UiButton></li>)}</ul>
    {next&&<UiButton disabled={busy} onClick={()=>void act(async live=>{const page=await api.routines(workspaceId,next);if(live()){setRows(old=>[...old,...page.items]);setNext(page.next_before);}})}>More routines</UiButton>}
    {formMode&&edit&&<form onSubmit={e=>{e.preventDefault();submit();}}><fieldset disabled={busy} className="permission-fields">
      <h4>{formMode==='new'?'New routine':'Create next draft version'}</h4>
      <label>Title<input required minLength={3} maxLength={120} value={draft.title} onChange={e=>patch('title',e.target.value)}/></label>
      <label>Objective<textarea required minLength={10} maxLength={8000} value={draft.objective} onChange={e=>patch('objective',e.target.value)}/></label>
      <label>Output contract<textarea required minLength={10} maxLength={2000} value={draft.output_contract} onChange={e=>patch('output_contract',e.target.value)}/></label>
      <div className="resource-history-controls"><label>Agent<select required value={draft.agent_id} onChange={e=>patch('agent_id',e.target.value)}><option value="">Select</option>{agents.filter(a=>a.enabled).map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
      <label>Model preset<select value={draft.model_preset} onChange={e=>patch('model_preset',e.target.value as RoutineDefinition['model_preset'])}>{(['default','economy','balanced','structured_output'] as const).map(x=><option key={x}>{x}</option>)}</select></label></div>
      <p>Workspace-only, text-only, no tool capabilities. Model configuration, confirmed price/capacity and budget are checked by the server before recording.</p>
      <div className="resource-history-controls"><label>Cadence<select value={draft.schedule.cadence} onChange={e=>schedule(e.target.value==='daily'?{cadence:'daily',weekday:null}:{cadence:'weekly',weekday:0})}><option>daily</option><option>weekly</option></select></label>
      {draft.schedule.cadence==='weekly'&&<label>Weekday<select value={draft.schedule.weekday??0} onChange={e=>schedule({weekday:Number(e.target.value)})}>{['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].map((x,i)=><option key={x} value={i}>{x}</option>)}</select></label>}
      <label>IANA time zone<input required maxLength={80} value={draft.schedule.zone} onChange={e=>schedule({zone:e.target.value})}/></label><label>Start date<input type="date" required min="2000-01-01" max="2100-12-31" value={draft.schedule.start_on} onChange={e=>schedule({start_on:e.target.value})}/></label><label>Local time<input required type="time" value={draft.schedule.local_time} onChange={e=>schedule({local_time:e.target.value})}/></label></div>
      <label>Budget unit<select value={draft.budget_unit} onChange={e=>patch('budget_unit',e.target.value as RoutineDefinition['budget_unit'])}><option value="USD">USD</option><option value="codex_credit">Codex credits</option></select></label>
      {numFields.map(([key,label,min,max])=><label key={key}>{label}<input required type="number" step={1} min={min} max={max} value={draft[key]} onChange={e=>patch(key,Number(e.target.value))}/></label>)}
      <label><input type="checkbox" required checked={visible} onChange={e=>setVisible(e.target.checked)}/> Confirm this definition is workspace-visible. Do not include credentials or private inputs.</label>
      <UiButton variant="primary" type="submit" disabled={!visible}>Record draft version</UiButton><UiButton onClick={()=>setFormMode(null)}>Cancel</UiButton></fieldset></form>}
    {selected&&<><h4>{selected.title}</h4><p>State {selected.state} · v{selected.latest_version} · generation {selected.generation}</p><code>{selected.version_sha256}</code><p role="status">{selected.execution_blocker}</p>
      <h5>Schedule preview only</h5><p>Skip missing and missed slots; use earliest UTC for repeated local time; overlap ceiling 1. No actual occurrences.</p><ul>{selected.schedule_preview.items.map(slot=><li key={slot.utc}>{slot.local} · {slot.utc}</li>)}</ul>{selected.schedule_preview.skipped_gap_dates.length>0&&<p>Skipped DST gap: {selected.schedule_preview.skipped_gap_dates.join(', ')}</p>}
      <details><summary>Exact definition and pinned model/budget</summary><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify({definition:selected.definition,pins:selected.pins},null,2)}</pre></details>
      <h5>Recorded decisions</h5><ul className="resource-history-list">{events.map(ev=><li key={ev.id}>#{ev.generation} · v{ev.routine_version} · {ev.kind} ({ev.authority})<span>{ev.note}</span><UiButton disabled={busy} onClick={()=>void act(async live=>{const h=await api.routineVersion(workspaceId,selected.id,ev.routine_version);if(live()){if(h.content_sha256!==ev.version_sha256)throw Error('Version binding changed');setHistorical(h);}})}>Inspect version</UiButton></li>)}</ul>
      {moreEvents!==null&&<UiButton disabled={busy} onClick={()=>void act(async live=>{const page=await api.routineEvents(workspaceId,selected.id,moreEvents);if(live()){setEvents(old=>[...old,...page.items]);setMoreEvents(page.next_before);}})}>Older decisions</UiButton>}
      {historical&&<details open><summary>Historical v{historical.version}</summary><code>{historical.content_sha256}</code><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(historical,null,2)}</pre></details>}
      {edit&&selected.state!=='archived'&&<UiButton disabled={busy} onClick={()=>{setDraft({...selected.definition,schedule:{...selected.definition.schedule}});setVisible(false);setFormMode('revise');}}>New version (owner only)</UiButton>}
      {((review&&selected.state==='draft')||(edit&&selected.state!=='archived'))&&<label>Decision note<textarea disabled={busy} maxLength={1000} value={note} onChange={e=>setNote(e.target.value)}/></label>}
      {review&&selected.state==='draft'&&<><p>{local?'Local confirmation is not independent review.':'Independent human review required.'}</p><UiButton disabled={busy||note.trim().length<10} onClick={()=>decision('accepted')}>Accept exact definition (no activation)</UiButton><UiButton disabled={busy||note.trim().length<10} onClick={()=>decision('changes_required')}>Request changes</UiButton></>}
      {edit&&selected.state==='reviewed'&&<UiButton disabled={busy||note.trim().length<10} onClick={()=>decision('pause')}>Pause (owner only)</UiButton>}{edit&&selected.state!=='archived'&&<UiButton disabled={busy||note.trim().length<10} onClick={()=>decision('archive')}>Archive (owner only)</UiButton>}</>}
  </UiPanel>;
}
