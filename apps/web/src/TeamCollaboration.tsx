import {useMemo,useState,type MouseEvent} from 'react';
import type {OrgAgent,OrgCollaboration,OrgRelation} from './api';
import {scopedCollaboration} from './features/maps/collaboration';
import {relationshipLabel} from './relationshipMap';
import {workspacePath} from './routes';
import './TeamCollaboration.css';

export default function TeamCollaboration({workspaceId,agents,relations,requests,navigate}:{workspaceId:string;agents:OrgAgent[];relations:OrgRelation[];requests:OrgCollaboration[];navigate:(path:string)=>void}){
  const [view,setView]=useState<'configured'|'recorded'>('configured');
  const data=useMemo(()=>scopedCollaboration(workspaceId,agents,relations,requests),[workspaceId,agents,relations,requests]);
  const name=(id:string)=>agents.find(agent=>agent.workspace_id===workspaceId&&agent.id===id)?.name??'Unavailable profile';
  const open=(path:string)=>(event:MouseEvent<HTMLAnchorElement>)=>{if(event.button===0&&!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey){event.preventDefault();navigate(path);}};
  return <section className="ux-team-collaboration" aria-label="Agent collaboration">
    <div className="ux-team-collaboration-head"><div><p className="eyebrow">COLLABORATION</p><h3>How Agents work together</h3></div>
      <div role="group" aria-label="Collaboration records"><button type="button" aria-pressed={view==='configured'} onClick={()=>setView('configured')}>Configured</button>
        <button type="button" aria-pressed={view==='recorded'} onClick={()=>setView('recorded')}>Recorded</button></div></div>
    {data.omitted>0&&<p role="status">Some links refer to unavailable profiles and are omitted.</p>}
    {view==='configured'?data.configured.length?<ul>{data.configured.map(relation=><li key={relation.id}>
      <strong>{name(relation.source_id)}</strong><span>{relationshipLabel[relation.kind]}</span><strong>{name(relation.target_id)}</strong>
    </li>)}</ul>:<p>No configured collaboration links. This does not mean no work has happened.</p>:
      data.recorded.length?<ul>{data.recorded.slice(0,20).map(request=>{const parent=request.parent_id?data.recorded.find(item=>item.id===request.parent_id):null;
        const children=data.recorded.filter(item=>item.parent_id===request.id);
        return <li key={request.id} className="recorded">
        <div><strong>{name(request.from_agent_id)}</strong><span>{request.kind}</span><strong>{name(request.to_agent_id)}</strong><small>{request.state}</small></div>
        <p>{request.purpose}</p><p className="ux-collaboration-meaning">{request.kind==='consult'?'Advice request; the accountable Task owner does not change.':
          request.kind==='delegate'?'Delegated work needs an explicit child return and review.':
          request.kind==='handoff'?'Recorded handoff request. Inspect the return before relying on it.':
          request.kind==='escalate'?'Escalation request; status is the recorded request state.':'Recorded report; no Task completion is inferred.'}</p>
        <details><summary>Request details</summary><p>Expected: {request.expected_result}</p>
          {request.response&&<p>Response: {request.response}</p>}
          {request.parent_id&&<p>Parent request: {parent?`${name(parent.from_agent_id)} → ${name(parent.to_agent_id)} · ${parent.state}`:'Outside the loaded requests'}</p>}
          {children.length>0&&<p>{children.length} loaded child {children.length===1?'request':'requests'}: {children.map(child=>`${child.kind} · ${child.state}`).join(', ')}</p>}
          {request.mission_id&&<a href={workspacePath(workspaceId,'missions',request.mission_id)} onClick={open(workspacePath(workspaceId,'missions',request.mission_id))}>Open related Mission</a>}
        </details>
      </li>})}</ul>:<p>No recorded collaboration requests in the loaded data.</p>}
    {view==='recorded'&&data.recorded.length>20&&<p>Showing 20 of {data.recorded.length} loaded requests. The full activity list is available below.</p>}
    <p className="ux-team-collaboration-note">Configuration is not execution. Consultation does not change the accountable Task owner.</p>
  </section>;
}
