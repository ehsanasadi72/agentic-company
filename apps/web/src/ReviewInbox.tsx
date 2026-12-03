import { useEffect, useRef, useState, type MouseEvent } from 'react';
import {useAccess} from './Access';
import {readContextVersion} from './pendingReads';
import { api, ApiError, type ReviewInbox as Inbox } from './api';
import { workspacePath } from './routes';
import { reviewLabel, reviewPath } from './reviewLinks';
import {Icon} from './ui/Icon';
import {UiSectionState} from './ui/Primitives';
import './ReviewInbox.css';
const effects: Record<string, string> = {
  functional_qa: 'Inspect the signed test results and record an independent QA decision for this revision.',
  plan: 'Approve the plan for internal work.',
  patch: 'Decide whether to accept the proposed code change.',
  execution: 'Review the recorded execution and its evidence.',
  task: 'Accept the task advice or request changes.',
};
export default function ReviewInbox({workspaceId,navigate}: {workspaceId:string;navigate:(path:string)=>void}) {
  const access=useAccess();
  const generation=useRef(0);
  const [offset,setOffset]=useState(0);
  const [data,setData]=useState<Inbox|null>(null),[error,setError]=useState(''),[forbidden,setForbidden]=useState(false),[revision,setRevision]=useState(0),[loading,setLoading]=useState(true);
  useEffect(()=>{
    const ticket=++generation.current, context=readContextVersion();
    const live=()=>ticket===generation.current&&context===readContextVersion();
    setError('');setForbidden(false);setData(null);setLoading(!!access);
    const invalidate=()=>{generation.current++;setData(null);setError('');setLoading(false);setOffset(0);};
    window.addEventListener('agentic_company:permissions-refresh',invalidate);
    window.addEventListener('agentic_company:session-expired',invalidate);
    if(access)void api.reviews(workspaceId,offset).then(value=>{if(live())setData(value);})
      .catch(e=>{if(live()){setData(null);setError(e instanceof Error?e.message:'Reviews unavailable');setForbidden(e instanceof ApiError&&[401,403].includes(e.status));}})
      .finally(()=>{if(live())setLoading(false);});
    return()=>{generation.current++;window.removeEventListener('agentic_company:permissions-refresh',invalidate);window.removeEventListener('agentic_company:session-expired',invalidate);};
  },[workspaceId,revision,offset,access]);
  const open=(path:string)=>(event:MouseEvent<HTMLAnchorElement>)=>{if(event.button===0&&!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey){event.preventDefault();navigate(path);}};
  if(!access)return <p role="status">Confirm workspace access to load decisions.</p>;
  return <section className="review-inbox" aria-label="Review inbox"><div className="section-heading"><div><h2>Awaiting decision</h2></div><button type="button" disabled={loading} onClick={()=>{setOffset(0);setRevision(v=>v+1);}}>Refresh reviews</button></div>
    {error&&<UiSectionState state={forbidden?'forbidden':'error'} onRetry={forbidden?undefined:()=>setRevision(v=>v+1)}/>}
    {loading&&<p role="status">Loading review requests…</p>}
    {data&&!loading&&!error&&<><p className="review-inbox-count">{data.items.length ? `Showing ${data.offset + 1}–${data.offset + data.items.length} of ${data.total}` : `${data.total} awaiting decision`}</p>
      {!data.items.length&&!error&&offset===0&&<div className="review-inbox-empty"><span aria-hidden="true"><Icon name="review"/></span><h3>No decisions waiting</h3><p>When a plan or change needs your decision, it appears here with its evidence. This queue does not confirm QA or release readiness.</p><div><a href={workspacePath(workspaceId,'missions')} onClick={open(workspacePath(workspaceId,'missions'))}>View missions →</a><a href={workspacePath(workspaceId,'tasks')} onClick={open(workspacePath(workspaceId,'tasks'))}>View tasks</a></div></div>}
      {!!data.items.length && <ul className="review-items">{data.items.map((item,i)=>{
        const path = reviewPath(workspaceId,item);
        const when = item.recorded_at && new Date(item.recorded_at);
        return <li key={item.kind + (item.review_id ?? item.task_id ?? item.mission_id + i)}>
          <a className="review-item" href={path} onClick={open(path)}>
            <div className="review-item-meta"><span>{reviewLabel(item.kind)}</span>
              {when && !Number.isNaN(when.getTime()) && <time dateTime={item.recorded_at}>{item.kind === 'functional_qa' || item.kind === 'patch' ? 'Created' : 'Updated'} {when.toLocaleString([], {dateStyle:'medium', timeStyle:'short'})}</time>}
            </div>
            <strong dir="auto">{item.title}</strong>
            {item.kind === 'functional_qa' && <small>{item.state === 'functional_qa_failed' ? 'Tests failed' : 'Tests passed'}</small>}
            {effects[item.kind] && <p className="quiet">{effects[item.kind]} {item.kind!=='functional_qa'?'This decision does not certify functional QA or authorize release.':''}</p>}
            <small>Recorded state: {item.state.replaceAll('_',' ')}</small>
            <div className="review-item-meta">
              <span>{item.projects?.length ? item.projects.map(project => <bdi key={project.id}>{project.name}</bdi>)
                : item.projects ? 'No linked project' : 'Project details at destination'}</span>
              {item.task_version != null && <span>Task v{item.task_version}</span>}
              {item.qa_version != null && <span>QA v{item.qa_version}</span>}
              {item.evidence_sha256 && <code title={item.evidence_sha256}>{item.evidence_sha256.slice(0,12)}</code>}
            </div>
          </a>
        </li>;
      })}</ul>}
      {(data.offset > 0 || data.truncated) && <div className="review-pages">
        <button disabled={offset===0||data.offset!==offset} onClick={()=>setOffset(v=>Math.max(0,v-100))}>Previous reviews</button><button disabled={!data.truncated||data.offset!==offset} onClick={()=>setOffset(v=>v+100)}>Next reviews</button>
      </div>}</>}
  </section>;
}
