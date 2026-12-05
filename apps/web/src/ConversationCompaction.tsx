import {useEffect,useRef,useState} from 'react';
import {ActionButton,useAccess} from './Access';
import {api,type ConversationMessage,type CompactionSource,type CompactionSelection,type CompactionPreview} from './api';
import {readContextVersion} from './pendingReads';

export default function ConversationCompaction({workspaceId,conversationId,targetId,messages,recorded,onRecorded,disabled}:{
  workspaceId:string;conversationId:string;targetId:string;messages:ConversationMessage[];recorded?:string;
  onRecorded:()=>void;disabled:boolean;
}){
  const access=useAccess();
  if(!access?.edit)return null;
  return <Editor key={workspaceId+':'+conversationId+':'+targetId+':'+access.role}
    workspaceId={workspaceId} conversationId={conversationId} targetId={targetId} messages={messages}
    recorded={recorded} onRecorded={onRecorded} disabled={disabled}/>;
}
function Editor({workspaceId,conversationId,targetId,messages,recorded,onRecorded,disabled}:{
  workspaceId:string;conversationId:string;targetId:string;messages:ConversationMessage[];recorded?:string;
  onRecorded:()=>void;disabled:boolean;
}){
  const [cutoff,setCutoff]=useState('');
  const [source,setSource]=useState<CompactionSource|null>(null);
  const [selected,setSelected]=useState<number[]>([]);
  const [constraints,setConstraints]=useState('');
  const [review,setReview]=useState<CompactionPreview|null>(null);
  const [confirmed,setConfirmed]=useState(false);
  const [saved,setSaved]=useState('');
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const ticket=useRef(0), locked=useRef(false), key=useRef(crypto.randomUUID());
  useEffect(()=>{
    const clear=()=>{ticket.current++;locked.current=false;setSource(null);setSelected([]);setReview(null);
      setConstraints('');setConfirmed(false);setSaved('');setCutoff('');setBusy(false);setError('');};
    window.addEventListener('agentic_company:permissions-refresh',clear);
    window.addEventListener('agentic_company:session-expired',clear);
    return()=>{ticket.current++;window.removeEventListener('agentic_company:permissions-refresh',clear);
      window.removeEventListener('agentic_company:session-expired',clear);};
  },[]);
  const target=messages.find(item=>item.id===targetId);
  const choices=messages.filter(item=>item.sequence>1&&target&&item.sequence<=target.sequence);
  function invalidate(){setReview(null);setConfirmed(false);key.current=crypto.randomUUID();}
  function selection():CompactionSelection{
    if(!source)throw Error('Load the exact history prefix first.');
    const excerpts=selected.slice().sort((x,y)=>x-y).map(index=>{
      const item=source.items.find(value=>value.index===index);
      if(!item)throw Error('Source excerpt changed.');
      return {index,start:0,end:Math.min(item.length,180)};
    });
    return {first_recent_message_id:cutoff,excerpts,current_constraints:constraints};
  }
  async function action(fn:(current:()=>boolean)=>Promise<void>){
    if(locked.current||disabled)return;locked.current=true;
    const id=++ticket.current,ctx=readContextVersion(),current=()=>id===ticket.current&&ctx===readContextVersion();
    setBusy(true);setError('');
    try{await fn(current);}catch(cause){if(current())setError(cause instanceof Error?cause.message:'Compaction unavailable.');}
    finally{if(current()){locked.current=false;setBusy(false);}}
  }
  if(recorded||saved)return <p className="quiet">Reviewed compaction is pinned to this turn. Canonical history is unchanged. Refresh the quote before dispatch.</p>;
  if(!target||target.sequence<2)return null;
  return <details>
    <summary>Optional conversation compaction</summary>
    <p>Keep all messages from a selected cutoff onwards. Review exact older excerpts and explicitly preserve current constraints.
      This extractive profile does not call a summarizing model or modify saved history.</p>
    <label>First recent message<select value={cutoff} disabled={busy||disabled} onChange={event=>{setCutoff(event.target.value);setSource(null);setSelected([]);invalidate();}}>
      <option value="">Choose cutoff</option>{choices.map(item=><option key={item.id} value={item.id}>Message {item.sequence}</option>)}
    </select></label>
    <button type="button" disabled={!cutoff||busy||disabled} onClick={()=>void action(async current=>{
      const next=await api.compactionSource(workspaceId,conversationId,targetId,cutoff);
      if(current()){setSource(next);setSelected([]);invalidate();}
    })}>Load older source</button>
    {source&&<>
      <p>{source.items.length} older items. Select up to 16 exact excerpts (first 180 characters each). Unselected content will not be sent in this turn.</p>
      <div style={{maxHeight:280,overflowY:'auto'}}>{source.items.map(item=><label key={item.index}>
        <input type="checkbox" checked={selected.includes(item.index)} disabled={busy||disabled||(!selected.includes(item.index)&&selected.length>=16)}
          onChange={event=>{setSelected(old=>event.target.checked?[...old,item.index]:old.filter(value=>value!==item.index));invalidate();}}/>
        {item.role} #{item.index}: {item.preview}
      </label>)}</div>
      <label>Current constraints to preserve<textarea rows={4} maxLength={2000} value={constraints}
        disabled={busy||disabled} onChange={event=>{setConstraints(event.target.value);invalidate();}}/></label>
      <button type="button" disabled={busy||disabled||!selected.length||!constraints.trim()}
        onClick={()=>void action(async current=>{
          const next=await api.previewCompaction(workspaceId,conversationId,targetId,selection());
          if(current()){if(next.source_sha256!==source.source_sha256)throw Error('History changed. Reload older source.');setReview(next);setConfirmed(false);}
        })}>Preview exact derived context</button>
    </>}
    {review&&<><p>{review.original_utf8_bytes.toLocaleString()} → {review.derived_utf8_bytes.toLocaleString()} context bytes; recent items preserved: {review.recent_item_count}.</p>
      <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{review.derived_context}</pre>
      <label><input type="checkbox" checked={confirmed} disabled={busy||disabled} onChange={event=>setConfirmed(event.target.checked)}/>
        I reviewed these excerpts and current constraints; omitted older text will not be sent for this turn.</label>
      <ActionButton type="button" disabled={busy||disabled||!confirmed} onClick={()=>void action(async current=>{
        const next=await api.confirmCompaction(workspaceId,conversationId,targetId,{...selection(),request_id:key.current,
          expected_selection_sha256:review.selection_sha256,confirm_current_constraints:true});
        if(current()){setSaved(next.selection_sha256);setReview(null);setSource(null);onRecorded();}
      })}>Pin reviewed compaction</ActionButton></>}
    {busy&&<p role="status">Reading or recording context…</p>}{error&&<p role="alert">{error}</p>}
  </details>;
}
