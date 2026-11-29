import {useEffect,useRef,useState} from 'react';
import {api,ApiError,type ConversationTurn} from './api';
import {workspacePath} from './routes';
import './ResponseEvidence.css';

type Reference=ConversationTurn['response_evidence'][number];
type Result={title:string;text:string;note:string;checkedAt:string};

export default function ResponseEvidence({workspaceId,conversationId,turnId,references}:{workspaceId:string;conversationId:string;turnId:string;references:Reference[]}){
  const [exporting,setExporting]=useState(false);
  const [error,setError]=useState('');
  const currentScope=useRef('');
  const scopeKey=`${workspaceId}:${conversationId}:${turnId}`;
  useEffect(()=>{currentScope.current=scopeKey;setExporting(false);setError('');return ()=>{currentScope.current='';};},[scopeKey]);
  async function downloadBrief(){
    if(exporting)return;
    setExporting(true);setError('');
    try{
      const report=await api.researchBrief(workspaceId,conversationId,turnId);
      if(currentScope.current!==scopeKey)return;
      const url=URL.createObjectURL(new Blob([report.markdown],{type:'text/plain;charset=utf-8'}));
      const link=document.createElement('a');
      link.href=url;link.download=report.filename;link.click();
      window.setTimeout(()=>URL.revokeObjectURL(url),1000);
    }catch(cause){if(currentScope.current===scopeKey)setError(cause instanceof Error?cause.message:'Could not export the research brief.');}
    finally{if(currentScope.current===scopeKey)setExporting(false);}
  }
  return <details className="response-evidence"><summary>Sources for this response ({references.length})</summary>
    <p>Inspect the exact recorded revision. Checking a reference does not run a model or confirm the answer’s factual accuracy.</p>
    {references.length>0&&references.every(reference=>reference.kind==='knowledge_quote')&&<button type="button"
      disabled={exporting} onClick={()=>void downloadBrief()}>{exporting?'Checking citations…':'Download research brief'}</button>}
    {error&&<p role="alert">{error}</p>}
    <ol>{references.map((reference,index)=><ReferenceCard key={[workspaceId,scopeKey,reference.kind,reference.kind==='knowledge_quote'?reference.source_id:reference.record_id,reference.revision,reference.content_sha256,index].join(':')} workspaceId={workspaceId} reference={reference} index={index}/>)}</ol>
  </details>;
}

function ReferenceCard({workspaceId,reference,index}:{workspaceId:string;reference:Reference;index:number}){
  const [state,setState]=useState<'idle'|'loading'|'ready'|'unavailable'|'changed'|'error'>('idle');
  const [result,setResult]=useState<Result|null>(null);
  const [message,setMessage]=useState('');
  const sequence=useRef(0),inFlight=useRef(false);
  const id=reference.kind==='knowledge_quote'?reference.source_id:reference.record_id;
  useEffect(()=>{
    const clear=()=>{sequence.current++;inFlight.current=false;setResult(null);setMessage('Access changed or was refreshed. Check the reference again before relying on it.');setState('unavailable');};
    window.addEventListener('agentic_company:permissions-refresh',clear);
    window.addEventListener('agentic_company:session-expired',clear);
    return()=>{sequence.current++;window.removeEventListener('agentic_company:permissions-refresh',clear);window.removeEventListener('agentic_company:session-expired',clear);};
  },[]);
  async function check(){
    if(inFlight.current)return;
    const ticket=++sequence.current;
    inFlight.current=true;setResult(null);setMessage('');setState('loading');
    try{
      if(!reference.content_sha256){setMessage('This older response has no pinned content hash. Its reference cannot be verified.');setState('unavailable');return;}
      let next:Result;
      if(reference.kind==='knowledge_quote'){
        const source=await api.knowledgeSource(workspaceId,id,reference.revision);
        if(ticket!==sequence.current)return;
        if(source.workspace_id!==workspaceId||source.id!==id||source.content_revision!==reference.revision||source.content_sha256!==reference.content_sha256)throw new Error('The source revision does not match the recorded reference.');
        if(source.status!=='active')throw new ApiError(404,'Reference unavailable');
        if(source.current_revision!==reference.revision){setMessage('A newer source revision exists. This citation is outdated; it has not been replaced with the newer content.');setState('changed');return;}
        const points=Array.from(source.content??'');
        if(!Number.isInteger(reference.start)||!Number.isInteger(reference.end)||reference.start<0||reference.end<=reference.start||reference.end>points.length||reference.end-reference.start>1000)throw new Error('The recorded quote range is invalid.');
        const quote=points.slice(reference.start,reference.end).join('');
        const verified=await api.verifyKnowledgeCitation(workspaceId,{source_id:id,source_title:source.title,revision:reference.revision,content_sha256:reference.content_sha256,start:reference.start,end:reference.end,quote,snippet:quote});
        if(verified.verified!==true||verified.source_id!==id||verified.revision!==reference.revision||verified.quote!==quote)throw new Error('The verification result does not match this reference.');
        next={title:source.title,text:quote,note:'Quote matches the currently accessible pinned source revision. Factual support still needs review.',checkedAt:new Date().toISOString()};
      }else{
        const memory=await api.memoryRecord(workspaceId,id,reference.revision);
        if(ticket!==sequence.current)return;
        if(memory.workspace_id!==workspaceId||memory.id!==id||memory.revision!==reference.revision||memory.content_sha256!==reference.content_sha256)throw new Error('The memory revision does not match the recorded reference.');
        if(memory.expired){setMessage('This memory has expired. It is not current evidence.');setState('unavailable');return;}
        if(memory.current_revision!==reference.revision){setMessage('This memory has been revised. The recorded revision has not been silently replaced.');setState('changed');return;}
        next={title:'Recorded memory',text:memory.content,note:`${memory.confidence_basis.replaceAll('_',' ')} memory · readable revision, not independently verified.`,checkedAt:new Date().toISOString()};
      }
      if(ticket===sequence.current){setResult(next);setState('ready');}
    }catch(error){
      if(ticket!==sequence.current)return;
      setResult(null);
      if(error instanceof ApiError&&[403,404].includes(error.status)){setState('unavailable');setMessage('This reference is unavailable. It may have been revoked, deleted, or removed from your access.');}
      else if(error instanceof ApiError&&error.status===409){setState('changed');setMessage('The reference changed or no longer matches. No quote is shown.');}
      else{setState('error');setMessage('Could not check this reference. No previously loaded quote is shown.');}
    }finally{if(ticket===sequence.current)inFlight.current=false;}
  }
  return <li className="response-reference"><div className="response-reference-heading"><strong>{reference.kind==='knowledge_quote'?'Source':'Memory'} {index+1} · revision {reference.revision}</strong>
    <button type="button" disabled={state==='loading'} onClick={()=>void check()}>{state==='loading'?'Checking reference…':result?'Recheck reference':'Check cited revision'}</button></div>
    {message&&<p role="status" className={`response-reference-${state}`}>{message}</p>}
    {result&&<div className="response-reference-result"><h4 dir="auto">{result.title}</h4><blockquote dir="auto">{result.text}</blockquote><p>{result.note}</p><small>Checked <time dateTime={result.checkedAt}>{new Date(result.checkedAt).toLocaleTimeString()}</time>. Access can change; recheck before relying on this reference.</small></div>}
    <details><summary>Recorded reference</summary><p>Record: <code dir="ltr">{id}</code></p>{reference.content_sha256&&<p>Content hash: <code dir="ltr">{reference.content_sha256}</code></p>}{reference.kind==='knowledge_quote'&&<p>Character range: {reference.start}–{reference.end}</p>}</details>
    <a href={workspacePath(workspaceId,'knowledge')} target="_blank" rel="noopener noreferrer">Manage sources and memory in a new tab</a>
  </li>;
}
