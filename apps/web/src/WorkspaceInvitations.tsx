import {useEffect, useRef, useState} from 'react';
import {useAccess} from './Access';
import {api, ApiError, setCSRFToken, type AuthSession, type MemberRole, type WorkspaceInvitation} from './api';
import {workspacePath} from './routes';
import './WorkspaceAdministration.css';

type RoleOption = {value:MemberRole; label:string; access:string};
type InvitationSecret = {id:string;token:string};

export function readInvitationFragment(fragment:string):InvitationSecret|null {
  const match = /^#workspace-invite=([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.([A-Za-z0-9_-]{43})$/.exec(fragment);
  return match ? {id:match[1],token:match[2]} : null;
}

export function InvitationLanding({invitation}:{invitation:InvitationSecret}) {
  const [auth,setAuth]=useState<AuthSession|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [unknown,setUnknown]=useState(false);
  const generation=useRef(0);
  const submitting=useRef(false);
  async function refresh(){
    const ticket=++generation.current;
    setLoading(true);setError('');setAuth(null);setCSRFToken(null);
    try {
      const session=await api.authSession();
      if(ticket!==generation.current)return;
      setAuth(session);setCSRFToken(session.csrf_token??null);
    } catch { if(ticket===generation.current)setError('Could not check the current sign-in.'); }
    finally {if(ticket===generation.current)setLoading(false);}
  }
  useEffect(()=>{
    void refresh();
    return()=>{++generation.current;};
  },[]);
  async function accept(){
    if(!auth?.authenticated||auth.mode!=='oidc'||submitting.current||unknown)return;
    const ticket=generation.current;
    submitting.current=true;setBusy(true);setError('');
    try {
      const result=await api.acceptWorkspaceInvitation(invitation.id,invitation.token);
      if(ticket===generation.current)window.location.assign(workspacePath(result.workspace_id));
    } catch(cause){
      if(ticket!==generation.current)return;
      const uncertain=!(cause instanceof ApiError)||cause.status===0||cause.status>=500;
      setUnknown(uncertain);
      setError(uncertain?'The acceptance result is unknown. Open your workspace directory to check access before trying again.':
        cause instanceof ApiError&&cause.status===401?'Sign in again and refresh your identity.':
        'Invitation unavailable for this account, expired, revoked or already used. Ask the administrator if you need a new invitation.');
    } finally {submitting.current=false;if(ticket===generation.current)setBusy(false);}
  }
  return <main className="content signin-page workspace-invitation-landing">
    <h1>Workspace invitation</h1>
    <p>Only the intended identity-provider account can accept this invitation. Acceptance grants the administrator-reviewed role, not an Agent profile.</p>
    {loading&&<p role="status">Checking your sign-in…</p>}
    {error&&<p role="alert">{error}</p>}
    {!loading&&auth?.mode==='local'&&<p>Invitations require OIDC mode.</p>}
    {!loading&&auth?.mode==='oidc'&&!auth.authenticated&&<><a className="primary-button" href="/api/auth/login" target="_blank" rel="noopener noreferrer">Sign in in a new tab</a>
      <p>Return to this tab after sign-in, then refresh your identity. The invitation is not sent to the identity provider or saved in browser storage.</p></>}
    {!loading&&auth?.mode==='oidc'&&auth.authenticated&&<>
      <p>Signed in as <strong><bdi>{auth.display_name??'Current account'}</bdi></strong>.</p>
      <button type="button" disabled={busy||unknown} onClick={()=>void accept()}>Accept invitation</button>
    </>}
    <button type="button" disabled={loading||busy} onClick={()=>void refresh()}>Refresh sign-in</button>
    <a href="/">Open workspace directory</a>
  </main>;
}

export default function WorkspaceInvitations({workspaceId,roles,onChanged}:{workspaceId:string;roles:RoleOption[];onChanged:()=>void}) {
  const access=useAccess();
  const [items,setItems]=useState<WorkspaceInvitation[]>([]);
  const [cursor,setCursor]=useState<string|null>(null);
  const [subject,setSubject]=useState('');
  const [role,setRole]=useState<MemberRole>('viewer');
  const [duration,setDuration]=useState(86400);
  const [link,setLink]=useState('');
  const [busy,setBusy]=useState(false);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [revoking,setRevoking]=useState('');
  const [unknown,setUnknown]=useState(false);
  const generation=useRef(0);
  const submitting=useRef(false);
  const requestId=useRef('');
  const secretField=useRef<HTMLInputElement>(null);

  async function refresh(after?:string){
    const ticket=++generation.current;
    setLoading(true);setError('');
    try {
      const page=await api.workspaceInvitations(workspaceId,after);
      if(ticket!==generation.current)return;
      setItems(prior=>after?[...prior,...page.items]:page.items);setCursor(page.next_cursor);
    } catch {if(ticket===generation.current){setError('Invitation history unavailable. Refresh access and try again.');if(!after){setItems([]);setCursor(null);}}}
    finally {if(ticket===generation.current)setLoading(false);}
  }
  useEffect(()=>{
    void refresh();
    const clear=()=>{++generation.current;setLink('');setItems([]);setCursor(null);setError('Access changed. Refresh invitations.');setLoading(false);setBusy(false);};
    window.addEventListener('agentic_company:session-expired',clear);
    window.addEventListener('agentic_company:permissions-refresh',clear);
    return()=>{++generation.current;window.removeEventListener('agentic_company:session-expired',clear);window.removeEventListener('agentic_company:permissions-refresh',clear);};
  },[workspaceId]);

  async function create(){
    if(!access?.manage||!subject||subject!==subject.trim()||submitting.current||unknown)return;
    submitting.current=true;setBusy(true);setError('');setNotice('');setLink('');
    const ticket=generation.current;
    if(!requestId.current)requestId.current=crypto.randomUUID();
    try {
      const created=await api.createWorkspaceInvitation(workspaceId,{request_id:requestId.current,subject,role,expires_in_seconds:duration});
      if(ticket!==generation.current)return;
      const url=new URL(created.invite_link);
      if(url.origin!==window.location.origin||!readInvitationFragment(url.hash))throw new Error('Invalid invitation link');
      setLink(url.href);setSubject('');requestId.current='';setNotice('Invitation created. Copy the link now; it cannot be recovered.');
      await refresh();onChanged();
    } catch(cause){
      if(ticket!==generation.current)return;
      const uncertain=!(cause instanceof ApiError)||cause.status===0||cause.status>=500;
      setUnknown(uncertain||cause instanceof ApiError&&cause.status===409);
      setError(uncertain?'Creation result unknown. Refresh the invitation history; revoke any unwanted invitation before creating another.':
        cause instanceof ApiError?cause.message:'Invitation creation failed.');
    } finally {submitting.current=false;setBusy(false);}
  }

  async function revoke(id:string){
    if(!access?.manage||submitting.current)return;
    submitting.current=true;setBusy(true);setError('');setNotice('');
    const ticket=generation.current;
    try {
      await api.revokeWorkspaceInvitation(workspaceId,id);
      if(ticket!==generation.current)return;
      setLink('');setRevoking('');setNotice('Invitation revoked.');await refresh();onChanged();
    } catch(cause){if(ticket===generation.current)setError(cause instanceof ApiError?cause.message:'Revocation result unknown. Refresh history.');}
    finally {submitting.current=false;setBusy(false);}
  }

  if(!access?.manage)return null;
  return <section aria-labelledby="workspace-invitations-heading">
    <h3 id="workspace-invitations-heading">Invite a person</h3>
    <p className="quiet">Use the exact OIDC subject (not an email address). The person must sign in as that identity. Links are single-use, expire, and are not emailed by Agentic Company.</p>
    <form className="workspace-invitation-form" onSubmit={event=>{event.preventDefault();void create();}}>
      <label>Identity provider subject<input required maxLength={255} value={subject} disabled={busy||unknown} onChange={event=>{setSubject(event.target.value);requestId.current='';}}/></label>
      <label>Role<select value={role} disabled={busy||unknown} onChange={event=>{setRole(event.target.value as MemberRole);requestId.current='';}}>{roles.map(item=><option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
      <label>Expires after<select value={duration} disabled={busy||unknown} onChange={event=>{setDuration(Number(event.target.value));requestId.current='';}}><option value={3600}>1 hour</option><option value={86400}>1 day</option><option value={604800}>7 days</option></select></label>
      <button type="submit" disabled={busy||loading||unknown}>Create invitation</button>
    </form>
    <p className="quiet">{roles.find(item=>item.value===role)?.access}</p>
    {notice&&<p role="status">{notice}</p>}
    {error&&<p role="alert">{error}</p>}
    {link&&<div className="workspace-invitation-link">
      <label>One-time share link<input ref={secretField} readOnly value={link}/></label>
      <button type="button" onClick={()=>{void navigator.clipboard.writeText(link).then(()=>setNotice('Invitation link copied.')).catch(()=>{secretField.current?.select();setNotice('Select and copy the link manually.');});}}>Copy link</button>
      <button type="button" onClick={()=>setLink('')}>Hide link</button>
    </div>}
    <button type="button" disabled={busy||loading} onClick={()=>void refresh()}>Refresh invitations</button>
    {unknown&&<button type="button" disabled={busy||loading} onClick={()=>{requestId.current='';setUnknown(false);setError('');}}>History reviewed — allow a new request</button>}
    {loading&&<p role="status">Loading invitations…</p>}
    {!items.length&&!loading&&<p className="quiet">No invitations loaded.</p>}
    <ul className="workspace-member-list">{items.map(item=><li key={item.id}>
      <div><strong><bdi>{item.subject}</bdi></strong><small>{roles.find(option=>option.value===item.role)?.label??item.role} · {item.state}</small><small>Expires {new Date(item.expires_at*1000).toLocaleString()}</small></div>
      {item.state==='pending'&&(revoking===item.id?<div className="workspace-member-actions"><button type="button" disabled={busy} onClick={()=>void revoke(item.id)}>Confirm revoke</button><button type="button" disabled={busy} onClick={()=>setRevoking('')}>Cancel</button></div>:<button type="button" disabled={busy} onClick={()=>setRevoking(item.id)}>Revoke</button>)}
    </li>)}</ul>
    {cursor&&<button type="button" disabled={busy||loading} onClick={()=>void refresh(cursor)}>Load older invitations</button>}
  </section>;
}
