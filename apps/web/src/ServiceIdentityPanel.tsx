import {useEffect,useRef,useState} from 'react';
import {api,type ServiceGrantPage,type ServiceGrant,type ServiceGrantCreate} from './api';

const empty=():ServiceGrantCreate=>({request_id:crypto.randomUUID(),client_id:'',subject:'',
  operation:'workspace.metadata.read',project_id:null,task_id:null,purpose:'',expires_in_seconds:86400});
const uuid=(value:string|null)=>!!value&&/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(value);

export default function ServiceIdentityPanel({workspaceId}:{workspaceId:string}) {
  const [page,setPage]=useState<ServiceGrantPage|null>(null);
  const [form,setForm]=useState<ServiceGrantCreate>(empty);
  const [confirmed,setConfirmed]=useState(false);
  const [revoking,setRevoking]=useState<string|null>(null);
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState('');
  const [error,setError]=useState('');
  const generation=useRef(0);

  function change(patch:Partial<ServiceGrantCreate>){
    setForm(value=>({...value,...patch,request_id:crypto.randomUUID()}));
    setConfirmed(false);
  }
  async function load(after?:string) {
    const current=++generation.current;setBusy(true);setError('');setPage(null);
    try {const result=await api.serviceGrants(workspaceId,after);if(current===generation.current)setPage(result);}
    catch(cause){if(current===generation.current)setError(cause instanceof Error?cause.message:'Service identity unavailable');}
    finally{if(current===generation.current)setBusy(false);}
  }
  useEffect(()=>{
    const reset=()=>{generation.current++;setPage(null);setForm(empty());setConfirmed(false);setRevoking(null);setBusy(false);setNotice('');};
    reset();void load();
    window.addEventListener('agentic_company:permissions-refresh',reset);
    window.addEventListener('agentic_company:session-expired',reset);
    return()=>{generation.current++;window.removeEventListener('agentic_company:permissions-refresh',reset);window.removeEventListener('agentic_company:session-expired',reset);};
  },[workspaceId]);
  const valid=!!form.client_id.trim()&&!!form.subject.trim()&&form.purpose.trim().length>=3&&
    (form.operation==='workspace.metadata.read'||(uuid(form.project_id)&&uuid(form.task_id)));
  async function create(){
    if(!page||!valid||!confirmed||busy)return;
    const current=++generation.current;setBusy(true);setError('');
    try {
      const row=await api.createServiceGrant(workspaceId,form);
      if(current!==generation.current)return;
      setForm(empty());setConfirmed(false);setNotice('Grant '+row.id+' recorded. This did not issue any credentials.');
      await load();
    }catch(cause){if(current===generation.current)setError(cause instanceof Error?cause.message:'Could not create service grant.');}
    finally{if(current===generation.current)setBusy(false);}
  }
  async function revoke(row:ServiceGrant){
    if(revoking!==row.id||busy)return;
    const current=++generation.current;setBusy(true);setError('');
    try{await api.revokeServiceGrant(workspaceId,row.id,row.version);
      if(current===generation.current){setRevoking(null);setNotice('Grant revoked. Future reads and intent revalidation are blocked.');await load();}}
    catch(cause){if(current===generation.current)setError(cause instanceof Error?cause.message:'Could not revoke service grant.');}
    finally{if(current===generation.current)setBusy(false);}
  }
  return <section aria-label="Service and workload identities">
    <h3>Service identities</h3>
    <p>Separate service-only bearer audience. Grants are exact, read-only and expiring. No human membership, review, execution, or token issuance is created here. Never paste client secrets or tokens.</p>
    <button type="button" disabled={busy} onClick={()=>void load()}>Refresh service identities</button>
    {page&&<>
      <p>Audience: <code dir="ltr">{page.audience}</code> · Required scope: <code>{page.scope}</code> · Token maximum: {page.token_max_seconds} seconds.</p>
      <form onSubmit={event=>{event.preventDefault();void create();}}>
        <label>Exact service client ID<input required maxLength={120} dir="ltr" disabled={busy} value={form.client_id} onChange={event=>change({client_id:event.target.value})}/></label>
        <label>Exact service account subject<input required maxLength={255} dir="ltr" disabled={busy} value={form.subject} onChange={event=>change({subject:event.target.value})}/></label>
        <label>Purpose<input required maxLength={240} dir="auto" disabled={busy} value={form.purpose} onChange={event=>change({purpose:event.target.value})}/></label>
        <label>Operation<select disabled={busy} value={form.operation} onChange={event=>change({operation:event.target.value as ServiceGrant["operation"],project_id:null,task_id:null})}>
          <option value="workspace.metadata.read">Workspace identity and state only</option>
          <option value="project.task.read">Exact Project Task state only</option></select></label>
        {form.operation==='project.task.read'&&<>
          <label>Project ID<input required maxLength={36} dir="ltr" disabled={busy} value={form.project_id??''} onChange={event=>change({project_id:event.target.value})}/></label>
          <label>Task ID<input required maxLength={36} dir="ltr" disabled={busy} value={form.task_id??''} onChange={event=>change({task_id:event.target.value})}/></label>
        </>}
        <label>Grant expiry<select disabled={busy} value={form.expires_in_seconds} onChange={event=>change({expires_in_seconds:Number(event.target.value)})}>
          <option value={3600}>1 hour</option><option value={86400}>1 day</option><option value={604800}>7 days</option><option value={2592000}>30 days</option></select></label>
        <label><input type="checkbox" checked={confirmed} disabled={busy} onChange={event=>setConfirmed(event.target.checked)}/> I reviewed the exact client, subject, operation, resource and expiry.</label>
        <button type="submit" disabled={busy||!valid||!confirmed}>Create exact read grant</button>
      </form>
      {page.items.length?<ul>{page.items.map(row=><li key={row.id}>
        <strong dir="auto">{row.purpose}</strong> · {row.enabled?(row.expired?'Expired':'Active'):'Revoked'}
        <p dir="ltr"><code>{row.client_id}</code> · <code>{row.subject}</code></p>
        <p>{row.operation} · Grant v{row.version} · Expires {new Date(row.expires_at*1000).toLocaleString()}</p>
        <p dir="ltr"><code>{row.id}</code>{row.project_id&&<> · Project {row.project_id} · Task {row.task_id}</>}</p>
        {row.enabled&&(revoking===row.id?<><p>Revoke this exact grant?</p><button type="button" disabled={busy} onClick={()=>void revoke(row)}>Confirm revocation</button><button type="button" disabled={busy} onClick={()=>setRevoking(null)}>Cancel</button></>:<button type="button" disabled={busy} onClick={()=>setRevoking(row.id)}>Revoke grant</button>)}
      </li>)}</ul>:<p>No service grants on this page.</p>}
      {page.next_cursor&&<button type="button" disabled={busy} onClick={()=>void load(page.next_cursor!)}>Next grants page</button>}
    </>}
    {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
  </section>;
}
