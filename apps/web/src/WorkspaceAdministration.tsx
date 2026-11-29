import {useEffect, useRef, useState} from 'react';
import {useAccess} from './Access';
import {api, type MemberRole, type OperationsSnapshot, type WorkspaceAudit, type WorkspaceMember} from './api';
import './WorkspaceAdministration.css';

const roles: {value:MemberRole; label:string; access:string}[] = [
  {value:'viewer',label:'Viewer',access:'Read workspace work and available evidence.'},
  {value:'editor',label:'Editor',access:'Create and edit work and report outcomes.'},
  {value:'reviewer',label:'Reviewer',access:'Read work and record review decisions.'},
  {value:'admin',label:'Admin',access:'Manage workspace access and configuration, edit work and review.'},
];

export default function WorkspaceAdministration({workspaceId,identityId}:{workspaceId:string;identityId:string}) {
  const access = useAccess();
  const [open,setOpen] = useState(false);
  if (!access?.manage) return null;
  return <details className="settings-disclosure" onToggle={event=>setOpen(event.currentTarget.open)}>
    <summary>Access, audit and operations</summary>
    {open && <Administration workspaceId={workspaceId} identityId={identityId} currentRole={access.role} oidc={access.mode==='oidc'}/>}
  </details>;
}

function Administration({workspaceId,identityId,oidc,currentRole}:{workspaceId:string;identityId:string;oidc:boolean;currentRole:string}) {
  const [members,setMembers] = useState<WorkspaceMember[]|null>(null);
  const [audit,setAudit] = useState<WorkspaceAudit[]|null>(null);
  const [operations,setOperations] = useState<OperationsSnapshot|null>(null);
  const [errors,setErrors] = useState<string[]>([]);
  const [loading,setLoading] = useState(true);
  const [saving,setSaving] = useState(false);
  const [message,setMessage] = useState('');
  const [subject,setSubject] = useState('');
  const [role,setRole] = useState<MemberRole>('viewer');
  const [removing,setRemoving] = useState('');
  const [query,setQuery] = useState('');
  const generation = useRef(0);
  const subjectField = useRef<HTMLInputElement>(null);

  async function refresh(){
    const token=++generation.current;
    setLoading(true);
    setErrors([]);
    const [memberResult,auditResult,operationsResult] = await Promise.allSettled([
      oidc?api.workspaceMembers(workspaceId):Promise.resolve([]),
      oidc?api.workspaceAudit(workspaceId):Promise.resolve([]),
      api.operationsSnapshot(workspaceId),
    ]);
    if(token!==generation.current)return;
    setMembers(memberResult.status==='fulfilled'?memberResult.value:null);
    setAudit(auditResult.status==='fulfilled'?auditResult.value:null);
    setOperations(operationsResult.status==='fulfilled'?operationsResult.value:null);
    setErrors([
      ...(memberResult.status==='rejected'?['Member access could not be loaded.']:[]),
      ...(auditResult.status==='rejected'?['Audit events could not be loaded.']:[]),
      ...(operationsResult.status==='rejected'?['Operations could not be loaded.']:[]),
    ]);
    setLoading(false);
  }

  useEffect(()=>{void refresh();return()=>{generation.current+=1;};},[workspaceId]);

  async function update(change:()=>Promise<unknown>,success:string){
    if(saving)return;
    setSaving(true);setErrors([]);setMessage('');
    try{
      await change();setSubject('');setRemoving('');setMessage(success);await refresh();
    }catch(error){setErrors([error instanceof Error?error.message:'Access could not be changed.']);}
    finally{setSaving(false);}
  }

  const memberSubjects=new Map(members?.map(member=>[member.principal_id,member.subject]));
  const matches=(audit??[]).filter(event=>[
    event.action,event.method,event.route,event.status_code,event.request_id,event.target_role,event.principal_id,event.target_principal_id,
    event.principal_id&&memberSubjects.get(event.principal_id),event.target_principal_id&&memberSubjects.get(event.target_principal_id),
  ].join(' ').toLowerCase().includes(query.toLowerCase().trim()));
  return <div className="workspace-administration">
    <div className="workspace-admin-toolbar"><button type="button" disabled={loading||saving} onClick={()=>void refresh()}>Refresh</button></div>
    {loading&&<p role="status">Loading workspace administration…</p>}
    {message&&<p role="status">{message}</p>}
    {errors.length>0&&<p role="alert">{errors.join(' ')}</p>}
    <section aria-labelledby="workspace-operations-heading"><h3 id="workspace-operations-heading">Operations</h3>
      {operations&&<><dl className="workspace-operation-metrics">
        <div><dt>Queued</dt><dd>{operations.active.queued??0}</dd></div>
        <div><dt>Dispatching</dt><dd>{operations.active.dispatching??0}</dd></div>
        <div><dt>Unknown outcomes</dt><dd>{operations.active.unknown??0}</dd></div>
        <div><dt>Completed runs created in the last 24 hours</dt><dd>{operations.recent.completed??0}</dd></div>
      </dl>
      {operations.oldest_queued_at&&<p>Oldest queued run <time dateTime={operations.oldest_queued_at}>{new Date(operations.oldest_queued_at).toLocaleString()}</time>. Check recorded worker observations if the queue stops moving.</p>}
      {(operations.active.unknown??0)>0&&<p>Check provider receipts before submitting another request.
        {' '}<a href="#model-budget">Review unresolved model requests</a></p>}
      <p className="quiet">Observed <time dateTime={operations.observed_at}>{new Date(operations.observed_at).toLocaleString()}</time></p>
      {operations.failures.length>0&&<div><h4>Run diagnostics in the last 24 hours</h4><ul>{operations.failures.map(item=><li key={item.reason}><code>{item.reason}</code> · {item.count}</li>)}</ul></div>}</>}
    </section>
    {oidc?<>
      <section aria-labelledby="workspace-members-heading"><h3 id="workspace-members-heading">Workspace members</h3>
        <p>Your effective role is <strong>{roles.find(option=>option.value===currentRole)?.label??currentRole}</strong>.</p>
        <form className="workspace-member-form" onSubmit={event=>{
          event.preventDefault();if(subject.trim())void update(()=>api.setWorkspaceMember(workspaceId,subject.trim(),role),'Member access saved.');
        }}>
          <label>Identity provider subject <input ref={subjectField} required maxLength={255} value={subject} onChange={event=>setSubject(event.target.value)}/></label>
          <div className="workspace-role-field">
            <label htmlFor="workspace-member-role">Role</label>
            <select id="workspace-member-role" value={role} aria-describedby="workspace-role-description" onChange={event=>setRole(event.target.value as MemberRole)}>
              {roles.map(option=><option key={option.value} value={option.value}>{option.label}</option>)}
            </select>
          </div>
          <button type="submit" disabled={saving}>Save access</button>
        </form>
        <p id="workspace-role-description" className="quiet">{roles.find(option=>option.value===role)?.access} Workspace access changes take effect for subsequent requests.</p>
        {members?.length===0&&<p>No workspace-specific grants.</p>}
        {!!members?.length&&<ul className="workspace-member-list">{members.map(member=><li key={member.principal_id}>
          <div><strong><bdi>{member.subject}</bdi>{member.principal_id===identityId?' (you)':''}</strong><small>{roles.find(item=>item.value===member.role)?.label}</small></div>
          {removing===member.principal_id?<div className="workspace-member-actions">
            <button type="button" disabled={saving} onClick={()=>void update(()=>api.removeWorkspaceMember(workspaceId,member.principal_id),'Member access removed.')}>Confirm removal</button>
            <button type="button" disabled={saving} onClick={()=>setRemoving('')}>Cancel</button></div>:
            <div className="workspace-member-actions"><button type="button" onClick={()=>{setSubject(member.subject);setRole(member.role);subjectField.current?.focus();}}>Edit access</button>
              <button type="button" disabled={saving} onClick={()=>setRemoving(member.principal_id)}>Remove access</button></div>}
        </li>)}</ul>}
      </section>
      <section aria-labelledby="workspace-audit-heading"><h3 id="workspace-audit-heading">Security audit</h3>
        <p className="quiet">Search the 200 most recent events recorded for this workspace.</p>
        <label>Filter latest audit events <input type="search" value={query} onChange={event=>setQuery(event.target.value)}/></label>
        {audit&&<p>{matches.length} of {audit.length} loaded events</p>}
        {!!matches.length&&<ul className="workspace-audit-list">{matches.map(event=><li key={event.id}>
          <strong>{event.action.replaceAll('_',' ')} · {event.status_code || 'Requested'}</strong>
          <small><time dateTime={new Date(event.created_at*1000).toISOString()}>{new Date(event.created_at*1000).toLocaleString()}</time> · {event.method} {event.route}</small>
          <small>Actor {event.principal_id ? <bdi>{memberSubjects.get(event.principal_id)??event.principal_id}</bdi> : 'Unavailable'} · Request <code>{event.request_id}</code></small>
          {event.target_principal_id&&<small>Target <bdi>{memberSubjects.get(event.target_principal_id)??event.target_principal_id}</bdi>
            {event.target_role&&<> · {roles.find(option=>option.value===event.target_role)?.label??event.target_role}</>}</small>}
        </li>)}</ul>}
      </section>
    </>:<p className="quiet">Workspace member roles and the security audit are available in OIDC mode.</p>}
  </div>;
}
