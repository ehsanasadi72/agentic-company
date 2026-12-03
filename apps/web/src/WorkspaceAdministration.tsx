import {useEffect, useRef, useState} from 'react';
import {ActionButton, useAccess} from './Access';
import {api, type MemberRole, type OperationsSnapshot, type WorkspaceAudit, type WorkspaceMember} from './api';
import './WorkspaceAdministration.css';
import WorkspaceInvitations from './WorkspaceInvitations';
import IdentityMappingPreview from './IdentityMappingPreview';
import ServiceIdentityPanel from './ServiceIdentityPanel';

const roles: {value:MemberRole; label:string; access:string}[] = [
  {value:'viewer',label:'Viewer',access:'Read workspace work and available evidence.'},
  {value:'editor',label:'Editor',access:'Create and edit work and report outcomes.'},
  {value:'reviewer',label:'Reviewer',access:'Read work and record review decisions.'},
  {value:'admin',label:'Admin',access:'Manage workspace access and configuration, edit work and review.'},
];
const auditActions = [
  ['membership_grant', 'Member access saved'],
  ['membership_revoke', 'Member access removed'],
  ['invitation_create', 'Invitation created'],
  ['invitation_revoke', 'Invitation revoked'],
  ['invitation_accept', 'Invitation accepted'],
  ['identity_mapping_activate', 'Identity mapping revision activated'],
  ['identity_managed_block', 'Managed identity block changed'],
  ['identity_service_grant', 'Service grant created'],
  ['identity_service_revoke', 'Service grant revoked'],
  ['access_denied', 'Access denied'],
  ['credential_profile_denied', 'Credential access denied'],
  ['authorized_mutation', 'Authorized change requested'],
  ['audit_export', 'Audit exported'],
];

export default function WorkspaceAdministration({workspaceId,identityId}:{workspaceId:string;identityId:string}) {
  const access = useAccess();
  const [open,setOpen] = useState(false);
  if (!access?.manage) return null;
  return <details className="settings-disclosure" onToggle={event=>setOpen(event.currentTarget.open)}>
    <summary>Members, identity, audit and operations</summary>
    {open && <Administration workspaceId={workspaceId} identityId={identityId} currentRole={access.role} oidc={access.mode==='oidc'}/>}
  </details>;
}

function Administration({workspaceId,identityId,oidc,currentRole}:{workspaceId:string;identityId:string;oidc:boolean;currentRole:string}) {
  const [members,setMembers] = useState<WorkspaceMember[]|null>(null);
  const [audit,setAudit] = useState<WorkspaceAudit[]|null>(null);
  const [auditAction,setAuditAction] = useState('');
  const [auditCursor,setAuditCursor] = useState<string|null>(null);
  const [auditLoading,setAuditLoading] = useState(false);
  const [auditError,setAuditError] = useState('');
  const [exporting,setExporting] = useState(false);
  const [exportNotice,setExportNotice] = useState('');
  const [exportError,setExportError] = useState('');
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
  const auditGeneration = useRef(0);
  const exportGeneration = useRef(0);
  const subjectField = useRef<HTMLInputElement>(null);

  async function refresh(){
    const token=++generation.current;
    setLoading(true);
    setErrors([]);
    const [memberResult,operationsResult] = await Promise.allSettled([
      oidc?api.workspaceMembers(workspaceId):Promise.resolve([]),
      api.operationsSnapshot(workspaceId),
    ]);
    if(token!==generation.current)return;
    setMembers(memberResult.status==='fulfilled'?memberResult.value:null);
    setOperations(operationsResult.status==='fulfilled'?operationsResult.value:null);
    setErrors([
      ...(memberResult.status==='rejected'?['Member access could not be loaded.']:[]),
      ...(operationsResult.status==='rejected'?['Operations could not be loaded.']:[]),
    ]);
    setLoading(false);
  }

  async function loadAudit(action: string, after?: string) {
    const token = ++auditGeneration.current;
    setAuditLoading(true);
    setAuditError('');
    if (!after) {
      setAudit(null);
      setAuditCursor(null);
    }
    try {
      const page = await api.workspaceAuditPage(workspaceId, action, after);
      if (token !== auditGeneration.current) return;
      setAudit(events => after ? [...(events ?? []), ...page.items] : page.items);
      setAuditCursor(page.next_cursor);
    } catch {
      if (token === auditGeneration.current) setAuditError(
        after ? 'Older audit events could not be loaded. Refresh the history or try again.' : 'Audit history could not be loaded.',
      );
    } finally {
      if (token === auditGeneration.current) setAuditLoading(false);
    }
  }

  async function refreshAll() {
    await Promise.all([refresh(), oidc ? loadAudit(auditAction) : undefined]);
  }

  useEffect(()=>{
    void refreshAll();
    return()=>{generation.current+=1; auditGeneration.current+=1; exportGeneration.current+=1;};
  },[workspaceId,oidc]);

  async function exportAudit() {
    if (exporting) return;
    const token = ++exportGeneration.current;
    const action = auditAction || null;
    setExporting(true);
    setExportNotice('');
    setExportError('');
    try {
      const result = await api.exportWorkspaceAudit(workspaceId, action);
      if (token !== exportGeneration.current) return;
      if (result.workspace_id !== workspaceId || result.action !== action) {
        throw new Error('The export does not match the current workspace and filter.');
      }
      const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2) + '\n'], {
        type: 'application/json',
      }));
      const link = document.createElement('a');
      link.href = url;
      link.download = 'workspace-security-audit.json';
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      const count = result.items.length;
      setExportNotice(`Downloaded ${count} ${count === 1 ? 'event' : 'events'}.${result.truncated ? ' Older matching events were omitted.' : ''}`);
    } catch (error) {
      if (token === exportGeneration.current) setExportError(
        error instanceof Error ? error.message : 'Audit export could not be downloaded.',
      );
    } finally {
      if (token === exportGeneration.current) setExporting(false);
    }
  }

  async function update(change:()=>Promise<unknown>,success:string){
    if(saving)return;
    setSaving(true);setErrors([]);setMessage('');
    try{
      await change();setSubject('');setRemoving('');setMessage(success);await refreshAll();
    }catch(error){setErrors([error instanceof Error?error.message:'Access could not be changed.']);}
    finally{setSaving(false);}
  }

  const memberSubjects=new Map(members?.map(member=>[member.principal_id,member.subject]));
  const matches=(audit??[]).filter(event=>[
    event.action,event.method,event.route,event.status_code,event.request_id,event.target_role,event.principal_id,event.target_principal_id,
    event.principal_id&&memberSubjects.get(event.principal_id),event.target_principal_id&&memberSubjects.get(event.target_principal_id),
  ].join(' ').toLowerCase().includes(query.toLowerCase().trim()));
  return <div className="workspace-administration">
    <div className="workspace-admin-toolbar"><button type="button" disabled={loading||saving||auditLoading} onClick={()=>void refreshAll()}>Refresh</button></div>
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
      <IdentityMappingPreview workspaceId={workspaceId}/>
      <ServiceIdentityPanel workspaceId={workspaceId}/>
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
      <WorkspaceInvitations key={workspaceId+":"+identityId} workspaceId={workspaceId} roles={roles} onChanged={()=>void refreshAll()}/>
      <section aria-labelledby="workspace-audit-heading"><h3 id="workspace-audit-heading">Security audit</h3>
        <div className="workspace-audit-filters">
          <label>Filter by action <select value={auditAction} disabled={exporting} onChange={event=>{
            const action = event.target.value;
            setAuditAction(action);
            void loadAudit(action);
          }}>
            <option value="">All actions</option>
            {auditActions.map(([value, label])=><option key={value} value={value}>{label}</option>)}
          </select></label>
          <label>Search loaded events <input type="search" value={query} onChange={event=>setQuery(event.target.value)}/></label>
        </div>
        <p className="quiet">Export up to 500 recent events for the selected action.</p>
        <ActionButton type="button" permission="manage" disabled={exporting} onClick={()=>void exportAudit()}>
          {exporting ? 'Preparing export…' : 'Export audit JSON'}
        </ActionButton>
        {exportNotice&&<p role="status">{exportNotice}</p>}
        {exportError&&<p role="alert">{exportError}</p>}
        {auditLoading&&<p role="status">Loading audit events…</p>}
        {auditError&&<p role="alert">{auditError}{!auditCursor&&<> <button type="button" onClick={()=>void loadAudit(auditAction)}>Retry audit history</button></>}</p>}
        {audit&&<p>{matches.length} of {audit.length} loaded events</p>}
        {audit?.length===0&&<p>No audit events for this action filter.</p>}
        {!!audit?.length&&matches.length===0&&<p>No loaded events match your search.</p>}
        {!!matches.length&&<ul className="workspace-audit-list">{matches.map(event=><li key={event.id}>
          <strong>{event.action.replaceAll('_',' ')} · {event.status_code || 'Requested'}</strong>
          <small><time dateTime={new Date(event.created_at*1000).toISOString()}>{new Date(event.created_at*1000).toLocaleString()}</time> · {event.method} {event.route}</small>
          <small>Actor {event.principal_id ? <bdi>{memberSubjects.get(event.principal_id)??event.principal_id}</bdi> : 'Unavailable'} · Request <code>{event.request_id}</code></small>
          {event.target_principal_id&&<small>Target <bdi>{memberSubjects.get(event.target_principal_id)??event.target_principal_id}</bdi>
            {event.target_role&&<> · {roles.find(option=>option.value===event.target_role)?.label??event.target_role}</>}</small>}
        </li>)}</ul>}
        {auditCursor&&<button type="button" disabled={auditLoading} onClick={()=>void loadAudit(auditAction,auditCursor)}>Load older events</button>}
      </section>
    </>:<p className="quiet">Workspace member roles and the security audit are available in OIDC mode.</p>}
  </div>;
}
