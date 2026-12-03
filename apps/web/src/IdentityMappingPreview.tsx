import {useEffect,useRef,useState} from 'react';
import {api,type IdentityMappingPreviewResult,type ManagedMappingConfig,type ManagedMemberPage,type ManagedMember} from './api';

const exampleRules = [{kind:'group',value:'/agentic-company/example/viewers',effect:'grant',role:'viewer'}];
const makeDraft = (config:ManagedMappingConfig) => JSON.stringify({
  version:config.version+1,rules:config.rules.length?config.rules:exampleRules,
  groups:['/agentic-company/example/viewers'],client_roles:{}
},null,2);

export default function IdentityMappingPreview({workspaceId}:{workspaceId:string}) {
  const [config,setConfig]=useState<ManagedMappingConfig|null>(null);
  const [draft,setDraft]=useState('');
  const [result,setResult]=useState<IdentityMappingPreviewResult|null>(null);
  const [members,setMembers]=useState<ManagedMemberPage|null>(null);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [confirm,setConfirm]=useState(false);
  const [enabled,setEnabled]=useState(true);
  const [busy,setBusy]=useState(false);
  const ticket=useRef(0);

  async function load(){
    const current=++ticket.current;
    setBusy(true);setError('');setConfig(null);setResult(null);setMembers(null);setConfirm(false);
    try {
      const [next,page]=await Promise.all([api.managedMapping(workspaceId),api.managedMembers(workspaceId)]);
      if(current!==ticket.current)return;
      setConfig(next);setDraft(makeDraft(next));setMembers(page);setEnabled(true);
    }catch(cause){if(current===ticket.current)setError(cause instanceof Error?cause.message:'Managed identity unavailable.');}
    finally{if(current===ticket.current)setBusy(false);}
  }
  useEffect(()=>{
    const reset=()=>{ticket.current++;setConfig(null);setMembers(null);setResult(null);setConfirm(false);setBusy(false);setDraft('');setNotice('');};
    void load();
    window.addEventListener('agentic_company:permissions-refresh',reset);
    window.addEventListener('agentic_company:session-expired',reset);
    return()=>{ticket.current++;window.removeEventListener('agentic_company:permissions-refresh',reset);window.removeEventListener('agentic_company:session-expired',reset);};
  },[workspaceId]);

  async function preview(){
    if(!config||busy)return;
    const current=++ticket.current;
    setBusy(true);setResult(null);setConfirm(false);setError('');setNotice('');
    try{
      const payload=JSON.parse(draft);
      if(payload.version!==config.version+1)throw new Error('Use the next exact mapping version.');
      const next=await api.previewIdentityMapping(workspaceId,{...payload,issuer:config.issuer});
      if(current===ticket.current)setResult(next);
    }catch(cause){if(current===ticket.current)setError(cause instanceof Error?cause.message:'Preview failed');}
    finally{if(current===ticket.current)setBusy(false);}
  }
  async function activate(){
    if(!config||!result||!confirm||busy)return;
    const current=++ticket.current;setBusy(true);setError('');
    try{
      const {version,rules}=JSON.parse(draft);
      await api.activateManagedMapping(workspaceId,{issuer:config.issuer,version,rules,enabled,
        expected_proposal_sha256:result.proposal_sha256});
      if(current!==ticket.current)return;
      setNotice('Mapping revision recorded. Existing managed leases are invalidated; a fresh sign-in is required.');
      await load();
    }catch(cause){if(current===ticket.current)setError(cause instanceof Error?cause.message:'Activation failed');}
    finally{if(current===ticket.current)setBusy(false);}
  }
  async function block(member:ManagedMember){
    if(busy)return;
    const current=++ticket.current;setBusy(true);setError('');
    try{
      await api.changeManagedMemberBlock(workspaceId,member.principal_id,
        {expected_version:member.block_version,blocked:!member.blocked});
      if(current===ticket.current){setNotice(member.blocked?'Block lifted; a fresh sign-in is required.':'Managed access revoked. Manual grants were not changed.');await load();}
    }catch(cause){if(current===ticket.current)setError(cause instanceof Error?cause.message:'Could not change block.');}
    finally{if(current===ticket.current)setBusy(false);}
  }
  async function nextPage(){
    if(!members?.next_cursor||busy)return;
    const current=++ticket.current;setBusy(true);
    try{const next=await api.managedMembers(workspaceId,members.next_cursor);if(current===ticket.current)setMembers(next);}
    catch(cause){if(current===ticket.current)setError(cause instanceof Error?cause.message:'Could not read managed memberships.');}
    finally{if(current===ticket.current)setBusy(false);}
  }

  return <section aria-label="Managed identity mapping">
    <h3>Group and client-role mapping</h3>
    <p>Directory mapping is separate from manual grants. The current supported managed role is read-only Viewer. Managed write, review and administrator roles cannot be activated.</p>
    <button type="button" disabled={busy} onClick={()=>void load()}>Refresh identity state</button>
    {config&&<>
      <p>Issuer: <code dir="ltr">{config.issuer}</code></p>
      <p>Current revision: {config.version||'None'} · {config.enabled?'Enabled':'Disabled'} · Maximum lease: {config.freshness_seconds} seconds.</p>
      <p>Use synthetic claims for the preview. Never paste tokens or a real directory export. Only verified browser login claims are reconciled.</p>
      <form onSubmit={event=>{event.preventDefault();void preview();}}>
        <label>Proposed revision and synthetic claims<textarea dir="ltr" rows={12} maxLength={32768} disabled={busy}
          value={draft} onChange={event=>{setDraft(event.target.value);setResult(null);setConfirm(false);}}/></label>
        <button type="submit" disabled={busy}>Preview mapping</button>
      </form>
      {result&&<div role="status">
        <p>Simulation: <strong>{result.outcome}</strong> · Proposed role: {result.proposed_role??'None'}</p>
        <p>Matched rules: {result.matched_rule_indexes.map(index=>index+1).join(', ')||'None'}</p>
        <p>Revision {result.version} digest <code dir="ltr">{result.proposal_sha256}</code></p>
        <p>The simulation has not changed membership.</p>
        <label><input type="checkbox" checked={enabled} disabled={busy} onChange={event=>{setEnabled(event.target.checked);setConfirm(false);}}/> Enable this revision</label>
        <label><input type="checkbox" checked={confirm} disabled={busy} onChange={event=>setConfirm(event.target.checked)}/> I reviewed the exact rules and understand that existing managed leases will be invalidated.</label>
        <button type="button" disabled={busy||!confirm} onClick={()=>void activate()}>Record reviewed revision</button>
      </div>}
      <h4>Managed membership and revocation</h4>
      {members?.items.length? <ul>{members.items.map(member=><li key={member.principal_id}>
        <code dir="ltr">{member.principal_id}</code> · {member.blocked?'Blocked':member.eligible_lease?'Current directory lease':'No current lease'}
        {member.policy_version!=null&&<> · Policy v{member.policy_version}</>}
        {member.expires_at!=null&&<> · Expires {new Date(member.expires_at*1000).toLocaleString()}</>}
        {member.manual_role&&<> · Separate manual role: {member.manual_role}</>}
        <button type="button" disabled={busy} onClick={()=>void block(member)}>{member.blocked?'Lift managed block':'Revoke managed access'}</button>
      </li>)}</ul>:<p>No managed identities on this page.</p>}
      {members?.next_cursor&&<button type="button" disabled={busy} onClick={()=>void nextPage()}>Next page</button>}
    </>}
    {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
  </section>;
}
