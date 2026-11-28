import {useEffect, useRef, useState} from 'react';
import {useAccess} from './Access';
import {api, type MemberRole, type OperationsSnapshot, type WorkspaceAudit, type WorkspaceMember} from './api';
import './WorkspaceAdministration.css';

const roles: {value:MemberRole; label:string}[] = [
  {value:'viewer',label:'Viewer'}, {value:'editor',label:'Editor'},
  {value:'reviewer',label:'Reviewer'}, {value:'admin',label:'Admin'},
];

export default function WorkspaceAdministration({workspaceId}:{workspaceId:string}) {
  const access = useAccess();
  const [open,setOpen] = useState(false);
  if (!access?.manage) return null;
  return <details className="settings-disclosure" onToggle={event=>setOpen(event.currentTarget.open)}>
    <summary>Access, audit and operations</summary>
    {open && <Administration workspaceId={workspaceId} oidc={access.mode==='oidc'}/>}
  </details>;
}

function Administration({workspaceId,oidc}:{workspaceId:string;oidc:boolean}) {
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

  const matches=(audit??[]).filter(event=>`${event.action} ${event.method} ${event.route} ${event.status_code} ${event.request_id}`.toLowerCase().includes(query.toLowerCase().trim()));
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
      {operations.oldest_queued_at&&<p>Oldest queued run <time dateTime={operations.oldest_queued_at}>{new Date(operations.oldest_queued_at).toLocaleString()}</time></p>}
      {operations.failures.length>0&&<div><h4>Run diagnostics in the last 24 hours</h4><ul>{operations.failures.map(item=><li key={item.reason}><code>{item.reason}</code> · {item.count}</li>)}</ul></div>}</>}
    </section>
    {oidc?<>
      <section aria-labelledby="workspace-members-heading"><h3 id="workspace-members-heading">Workspace members</h3>
        <form className="workspace-member-form" onSubmit={event=>{
          event.preventDefault();if(subject.trim())void update(()=>api.setWorkspaceMember(workspaceId,subject.trim(),role),'Member access saved.');
        }}>
          <label>Identity provider subject <input required maxLength={255} value={subject} onChange={event=>setSubject(event.target.value)}/></label>
          <label>Role <select value={role} onChange={event=>setRole(event.target.value as MemberRole)}>{roles.map(option=><option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
          <button type="submit" disabled={saving}>Save access</button>
        </form>
        {members?.length===0&&<p>No workspace-specific grants.</p>}
        {!!members?.length&&<ul className="workspace-member-list">{members.map(member=><li key={member.principal_id}>
          <div><strong><bdi>{member.subject}</bdi></strong><small>{roles.find(item=>item.value===member.role)?.label}</small></div>
          {removing===member.principal_id?<div className="workspace-member-actions">
            <button type="button" disabled={saving} onClick={()=>void update(()=>api.removeWorkspaceMember(workspaceId,member.principal_id),'Member access removed.')}>Confirm removal</button>
            <button type="button" disabled={saving} onClick={()=>setRemoving('')}>Cancel</button></div>:
            <div className="workspace-member-actions"><button type="button" onClick={()=>{setSubject(member.subject);setRole(member.role);}}>Edit access</button>
              <button type="button" disabled={saving} onClick={()=>setRemoving(member.principal_id)}>Remove access</button></div>}
        </li>)}</ul>}
      </section>
      <section aria-labelledby="workspace-audit-heading"><h3 id="workspace-audit-heading">Security audit</h3>
        <label>Filter latest audit events <input type="search" value={query} onChange={event=>setQuery(event.target.value)}/></label>
        {audit&&<p>{matches.length} of {audit.length} loaded events</p>}
        {!!matches.length&&<ul className="workspace-audit-list">{matches.map(event=><li key={event.id}>
          <strong>{event.action.replaceAll('_',' ')} · {event.status_code || 'Requested'}</strong>
          <small><time dateTime={new Date(event.created_at*1000).toISOString()}>{new Date(event.created_at*1000).toLocaleString()}</time> · {event.method} {event.route}</small>
          <small>Request <code>{event.request_id}</code>{event.target_role&&<> · {event.target_role}</>}</small>
        </li>)}</ul>}
      </section>
    </>:<p className="quiet">Workspace member roles and the security audit are available in OIDC mode.</p>}
  </div>;
}
