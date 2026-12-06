import {useEffect, useRef, useState} from 'react';
import {ActionButton, ActionForm} from './Access';
import {api, type MemoryNoteKind, type MemoryRecord} from './api';
import {SummaryRevision} from './ConversationSummary';
import {conversationPath} from './routes';
import {MemoryStudioPanel, MemoryTimeline} from './MemoryStudio';
import './MemoryPanel.css';

function utcExpiry(value:string):string|null {
  if(!value)return null;
  const date=new Date(value);
  if(Number.isNaN(date.getTime()))throw new Error('Choose a valid expiry date and time.');
  return date.toISOString();
}

function localExpiry(value:string|null):string {
  if(!value)return '';
  const date=new Date(value);
  return new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);
}

function memoryBasis(basis:MemoryRecord['confidence_basis']) {
  switch (basis) {
    case 'conversation_excerpt': return 'Conversation excerpts';
    case 'model_suggested': return 'Model suggestion';
    case 'self_reported': return 'Self reported';
  }
}

function memoryKind(kind:MemoryRecord['kind']) {
  return kind==='conversation_summary'?'Conversation summary':kind==='fact'?'Recorded fact':kind==='preference'?'Preference':kind;
}

export default function MemoryPanel({workspaceId}:{workspaceId:string}) {
  const [items,setItems]=useState<MemoryRecord[]>([]);
  const [cursor,setCursor]=useState<string|null>(null);
  const [selected,setSelected]=useState<MemoryRecord|null>(null);
  const [studioEpoch,setStudioEpoch]=useState(0);
  const [creating,setCreating]=useState(false);
  const [kind,setKind]=useState<MemoryNoteKind>('fact');
  const [visibility,setVisibility]=useState<MemoryRecord['visibility']>('private');
  const [confirmed,setConfirmed]=useState(false);
  const [content,setContent]=useState('');
  const [expiry,setExpiry]=useState('');
  const [revisionText,setRevisionText]=useState('');
  const [revisionExpiry,setRevisionExpiry]=useState('');
  const [revisingSummary,setRevisingSummary]=useState(false);
  const [loading,setLoading]=useState(true);
  const [listState,setListState]=useState<'unconfirmed'|'ready'|'failed'>('unconfirmed');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [query,setQuery]=useState('');
  const [hits,setHits]=useState<Awaited<ReturnType<typeof api.searchMemory>>['items']|null>(null);
  const [searchError,setSearchError]=useState('');
  const [preview,setPreview]=useState<Awaited<ReturnType<typeof api.previewReferences>>|null>(null);
  const previewTicket=useRef(0);
  const [searching,setSearching]=useState(false);
  const searchTicket=useRef(0);
  const [attemptedCreate,setAttemptedCreate]=useState(false);
  const [attemptedRevision,setAttemptedRevision]=useState(false);
  const createKey=useRef(crypto.randomUUID());
  const revisionKey=useRef(crypto.randomUUID());
  const listTicket=useRef(0);
  const detailTicket=useRef(0);

  function clearRelatedMemory(){
    detailTicket.current++;searchTicket.current++;previewTicket.current++;
    setSelected(null);setHits(null);setPreview(null);setSearching(false);setSearchError('');
  }

  async function load(after?:string){
    const ticket=++listTicket.current;
    setLoading(true);
    try {const page=await api.memoryRecords(workspaceId,after);
      if(ticket!==listTicket.current)return;
      if(!after&&!page.items.length&&!page.next_cursor)clearRelatedMemory();
      setItems(rows=>after?[...rows,...page.items.filter(item=>!rows.some(row=>row.id===item.id))]:page.items);
      setCursor(page.next_cursor);setListState('ready');setError('');}
    catch {
      if(ticket!==listTicket.current)return;
      clearRelatedMemory();setItems([]);setCursor(null);setListState('failed');
    }
    finally{if(ticket===listTicket.current)setLoading(false);}
  }
  async function open(id:string,revision?:number,expected?:Awaited<ReturnType<typeof api.searchMemory>>['items'][number]){
    const ticket=++detailTicket.current;
    try {const row=await api.memoryRecord(workspaceId,id,revision);
      if(ticket!==detailTicket.current)return;
      if(expected&&(row.revision!==expected.revision||row.content_sha256!==expected.content_sha256||row.expired||row.source_unavailable)){
        setSelected(null);setHits(null);setPreview(null);setSearchError('This memory is no longer available at that revision. Search again.');return;
      }
      setSelected(row);setRevisingSummary(false);setRevisionText(row.content);setRevisionExpiry(localExpiry(row.expires_at));
      setAttemptedRevision(false);revisionKey.current=crypto.randomUUID();setError('');}
    catch(cause){if(ticket===detailTicket.current){setSelected(null);setError(cause instanceof Error?cause.message:'Could not open memory');}}
  }
  useEffect(()=>{const clear=()=>{listTicket.current++;clearRelatedMemory();setItems([]);setCursor(null);setQuery('');setContent('');setRevisionText('');setConfirmed(false);setCreating(false);setLoading(false);setListState('unconfirmed');setError('');};
    clear();void load();
    window.addEventListener('agentic_company:permissions-refresh',clear);window.addEventListener('agentic_company:session-expired',clear);
    return()=>{listTicket.current++;detailTicket.current++;searchTicket.current++;previewTicket.current++;window.removeEventListener('agentic_company:permissions-refresh',clear);window.removeEventListener('agentic_company:session-expired',clear);};},[workspaceId]);

  async function search(){
    const ticket=++searchTicket.current;previewTicket.current++;setSearching(true);setSearchError('');setHits(null);setPreview(null);
    try {const result=await api.searchMemory(workspaceId,query.trim());if(ticket===searchTicket.current)setHits(result.items);}
    catch {if(ticket===searchTicket.current){setSelected(null);setSearchError('Memory search failed. Refresh and try again.');}}
    finally {if(ticket===searchTicket.current)setSearching(false);}
  }
  async function previewHit(hit:Awaited<ReturnType<typeof api.searchMemory>>['items'][number]){
    const ticket=++previewTicket.current;
    setPreview(null);setSearchError('');
    try {const result=await api.previewReferences(workspaceId,[],[hit]);if(ticket===previewTicket.current)setPreview(result);}
    catch {if(ticket===previewTicket.current){setHits(null);setSearchError('This memory changed, expired, or is no longer readable. Search again.');}}
  }

  async function create(){
    if(busy)return;
    setBusy(true);setAttemptedCreate(true);setError('');
    try {const row=await api.createMemory(workspaceId,{request_id:createKey.current,
      kind,content,visibility,confirm_workspace_visibility:visibility==='workspace'&&confirmed,
      source_turn_id:null,expires_at:utcExpiry(expiry)});
      createKey.current=crypto.randomUUID();setAttemptedCreate(false);setContent('');setExpiry('');setConfirmed(false);setCreating(false);
      searchTicket.current++;previewTicket.current++;setHits(null);setPreview(null);setStudioEpoch(value=>value+1);await load();await open(row.id);}
    catch(cause){setError(cause instanceof Error?cause.message:'Could not save memory');}
    finally{setBusy(false);}
  }
  async function revise(){
    if(!selected||busy)return;
    setBusy(true);setAttemptedRevision(true);setError('');
    try {const row=await api.reviseMemory(workspaceId,selected.id,{request_id:revisionKey.current,
      expected_version:selected.version,content:revisionText,source_turn_id:null,
      expires_at:utcExpiry(revisionExpiry)});
      revisionKey.current=crypto.randomUUID();setAttemptedRevision(false);searchTicket.current++;previewTicket.current++;setHits(null);setPreview(null);setStudioEpoch(value=>value+1);await load();await open(row.id);}
    catch(cause){setError(cause instanceof Error?cause.message:'Could not save memory revision');}
    finally{setBusy(false);}
  }
  async function forget(){
    if(!selected||busy||!window.confirm('Forget this memory and delete its stored revisions?'))return;
    setBusy(true);setError('');
    try {await api.forgetMemory(workspaceId,selected.id,selected.version);
      setSelected(null);searchTicket.current++;previewTicket.current++;setHits(null);setPreview(null);setStudioEpoch(value=>value+1);await load();}
    catch(cause){setError(cause instanceof Error?cause.message:'Could not forget memory');}
    finally{setBusy(false);}
  }

  function summarySaved(row:MemoryRecord, ticket:number){
    if(ticket!==detailTicket.current)return;
    setRevisingSummary(false);searchTicket.current++;previewTicket.current++;
    setHits(null);setPreview(null);setStudioEpoch(value=>value+1);void load();void open(row.id);
  }
  const summaryTicket=detailTicket.current;

  return <section className="memory-panel" aria-label="Workspace memory">
    <p>Store a note you reviewed. Private is the default. Model-suggested notes stay marked as suggestions; none are added to Agent context automatically.</p>
    <form className="memory-search" onSubmit={event=>{event.preventDefault();void search();}}><label>Search memory<input required maxLength={120} value={query} placeholder="Find a note or preference" onChange={event=>setQuery(event.target.value)}/></label><button type="submit" disabled={searching||!query.trim()}>Search</button></form>
    {searching&&<p role="status">Searching memories…</p>}{searchError&&<p role="alert">{searchError}</p>}
    {hits&&(hits.length===0?<p>No matching memory.</p>:<ul>{hits.map(hit=><li key={hit.record_id}><button type="button" onClick={()=>void open(hit.record_id,undefined,hit)}>{memoryKind(hit.kind)} · revision {hit.revision} · {memoryBasis(hit.confidence_basis)}</button><button type="button" onClick={()=>void previewHit(hit)}>Preview reference</button><p>{hit.snippet}</p></li>)}</ul>)}
    {preview&&<div role="status"><p>Reference preview only. This text was not sent to a model.</p><pre>{preview.items[0].text}</pre></div>}
    {error&&<p role="alert">{error}</p>}
    <MemoryStudioPanel key={workspaceId+':'+studioEpoch} workspaceId={workspaceId} onOpen={id=>void open(id)} onSaved={id=>{searchTicket.current++;previewTicket.current++;setHits(null);setPreview(null);void load();void open(id);}}/>
    <div className="memory-toolbar"><div><h3>Saved memories</h3><p>Current notes you can read in this workspace.</p></div><div><ActionButton permission="edit" type="button" className="memory-new-button" aria-expanded={creating} onClick={()=>setCreating(value=>!value)}>{creating?'Cancel':'＋ New memory'}</ActionButton><button type="button" disabled={loading} onClick={()=>{clearRelatedMemory();void load();}}>Refresh</button></div></div>
    {creating&&<div className="memory-create"><h3>New memory</h3>
      <ActionForm permission="edit" onSubmit={event=>{event.preventDefault();void create();}}>
        <label>Type<select value={kind} disabled={attemptedCreate} onChange={event=>setKind(event.target.value as MemoryNoteKind)}>
          <option value="fact">Fact</option><option value="preference">Preference</option><option value="procedure">Procedure</option></select></label>
        <label>Access<select value={visibility} disabled={attemptedCreate} onChange={event=>{setVisibility(event.target.value as MemoryRecord['visibility']);setConfirmed(false);}}>
          <option value="private">Only me</option><option value="workspace">Workspace members</option></select></label>
        {visibility==='workspace'&&<label className="memory-create-share"><input type="checkbox" checked={confirmed} disabled={attemptedCreate} onChange={event=>setConfirmed(event.target.checked)}/> I approve sharing this memory with Workspace members.</label>}
        <label className="memory-create-main">Memory text<textarea required maxLength={2000} value={content} disabled={attemptedCreate} onChange={event=>setContent(event.target.value)}/></label>
        <label>Expires (optional)<input type="datetime-local" value={expiry} disabled={attemptedCreate} onChange={event=>setExpiry(event.target.value)}/></label>
        <ActionButton permission="edit" type="submit" disabled={busy||visibility==='workspace'&&!confirmed}>{attemptedCreate?'Retry same save':'Save memory'}</ActionButton>
      </ActionForm>
      {attemptedCreate&&!busy&&<button type="button" onClick={()=>{createKey.current=crypto.randomUUID();setAttemptedCreate(false);setError('');}}>Start a new memory request</button>}
    </div>}
    <div className={`memory-layout ${selected?'':'memory-layout-empty'}`}><aside>
      {loading?<p role="status">Loading memories…</p>:listState==='failed'?<p role="alert">Memories could not be loaded. Refresh to try again.</p>:listState==='unconfirmed'?null:items.length===0?<div className="memory-empty"><h4>No memories saved yet</h4><p>Save a note you want to keep available and correct later.</p></div>:<ul>{items.map(row=><li key={row.id}>
        <button type="button" aria-pressed={selected?.id===row.id} onClick={()=>void open(row.id)}>{memoryKind(row.kind)} · v{row.current_revision} · {row.expired?'expired':row.visibility}</button>
      </li>)}</ul>}
      {cursor&&<button type="button" disabled={loading} onClick={()=>void load(cursor)}>Load more</button>}
    </aside>{selected&&<div>
      <h3>{memoryKind(selected.kind)} · revision {selected.revision} of {selected.current_revision}</h3>
      <p>{selected.visibility==='private'?'Only you':'Workspace members'} · {selected.expired?'Expired':'Active'} · {memoryBasis(selected.confidence_basis)}</p>
      {selected.source_unavailable?<p>This memory’s source is unavailable.</p>:<pre dir="auto">{selected.content}</pre>}
      {selected.source_conversation_id&&<p><a href={conversationPath(workspaceId,selected.source_conversation_id)}>Open source conversation</a>
        {selected.source_messages?.length?` · Messages ${selected.source_messages.map(item=>item.sequence).join(', ')}`:''}</p>}
      {selected.source_kind==='conversation_response'&&<p>Source is a private Agent reply.</p>}
      {selected.expires_at&&<p>Expires <time dateTime={selected.expires_at}>{new Date(selected.expires_at).toLocaleString()}</time></p>}
      <MemoryTimeline workspaceId={workspaceId} record={selected}/>
      <label>View revision<select value={selected.revision} onChange={event=>void open(selected.id,Number(event.target.value))}>
        {Array.from({length:selected.current_revision},(_,index)=>index+1).map(number=><option key={number} value={number}>{number}</option>)}
      </select></label>
      {selected.owner_is_current_user&&selected.revision===selected.current_revision&&<>
        {selected.kind==='conversation_summary'?selected.source_conversation_id&&<>
          <ActionButton permission="edit" type="button" disabled={busy} aria-expanded={revisingSummary}
            onClick={()=>setRevisingSummary(value=>!value)}>{revisingSummary?'Close summary editor':'Revise excerpts'}</ActionButton>
          {revisingSummary&&<SummaryRevision key={selected.id+':'+selected.version} workspaceId={workspaceId}
            conversationId={selected.source_conversation_id} revision={selected} onSaved={row=>summarySaved(row,summaryTicket)}/>}
        </>:<>
        <ActionForm permission="edit" onSubmit={event=>{event.preventDefault();void revise();}}>
          <label>Correct memory<textarea required maxLength={2000} value={revisionText} disabled={attemptedRevision} onChange={event=>setRevisionText(event.target.value)}/></label>
          <label>Expires (optional)<input type="datetime-local" value={revisionExpiry} disabled={attemptedRevision} onChange={event=>setRevisionExpiry(event.target.value)}/></label>
          <p>A correction creates a new self-reported revision and supersedes the current one.</p>
          <ActionButton permission="edit" type="submit" disabled={busy}>{attemptedRevision?'Retry same correction':'Save correction'}</ActionButton>
        </ActionForm>
        {attemptedRevision&&!busy&&<button type="button" onClick={()=>{revisionKey.current=crypto.randomUUID();setAttemptedRevision(false);setError('');}}>Start a new correction request</button>}
        </>}
        <ActionButton permission="edit" type="button" disabled={busy||revisingSummary} onClick={()=>void forget()}>Forget and delete revisions</ActionButton>
      </>}
    </div>}</div>
  </section>;
}
