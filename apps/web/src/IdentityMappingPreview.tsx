import {useEffect,useRef,useState} from 'react';
import {api,type IdentityMappingPreviewResult} from './api';

const sample=JSON.stringify({version:1,rules:[
  {kind:'group',value:'/agentic-company/example/viewers',effect:'grant',role:'viewer'},
  {kind:'client_role',client_id:'agentic-company-api',value:'workspace-editor',effect:'grant',role:'editor'}
],groups:['/agentic-company/example/viewers'],client_roles:{}},null,2);

export default function IdentityMappingPreview({workspaceId}:{workspaceId:string}) {
  const [issuer,setIssuer]=useState('');
  const [draft,setDraft]=useState(sample);
  const [result,setResult]=useState<IdentityMappingPreviewResult|null>(null);
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const ticket=useRef(0);
  useEffect(()=>{
    const reset=()=>{ticket.current++;setIssuer('');setResult(null);setBusy(false);setDraft(sample);};
    reset();
    const current=++ticket.current;
    void api.identityMappingConfiguration(workspaceId).then(data=>{if(current===ticket.current)setIssuer(data.issuer);})
      .catch(()=>{if(current===ticket.current)setError('Identity configuration unavailable.');});
    window.addEventListener('agentic_company:permissions-refresh',reset);
    window.addEventListener('agentic_company:session-expired',reset);
    return()=>{ticket.current++;window.removeEventListener('agentic_company:permissions-refresh',reset);window.removeEventListener('agentic_company:session-expired',reset);};
  },[workspaceId]);
  async function preview(){
    if(!issuer||busy)return;
    const current=++ticket.current;
    setBusy(true);setResult(null);setError('');
    try{
      const payload=JSON.parse(draft);
      const next=await api.previewIdentityMapping(workspaceId,{...payload,issuer});
      if(current===ticket.current)setResult(next);
    }catch(cause){if(current===ticket.current)setError(cause instanceof Error?cause.message:'Preview failed');}
    finally{if(current===ticket.current)setBusy(false);}
  }
  return <section aria-label="Identity mapping preview">
    <h3>Group and client-role mapping preview</h3>
    <p>Configured issuer: <code dir="ltr">{issuer||'Unavailable'}</code></p>
    <p>Use synthetic claim values only, not tokens or real directory exports. This read-only simulation does not authenticate a user, save rules, change roles or enable managed membership.</p>
    <form onSubmit={event=>{event.preventDefault();void preview();}}>
      <label>Proposed versioned rules and sample claims<textarea dir="ltr" rows={12} maxLength={32768} disabled={busy} value={draft} onChange={event=>{setDraft(event.target.value);setResult(null);}}/></label>
      <button type="submit" disabled={!issuer||busy}>Preview mapping</button>
    </form>
    {result&&<div role="status"><p>Outcome: <strong>{result.outcome}</strong> · Proposed role: {result.proposed_role??'None'}</p><p>Matched rules: {result.matched_rule_indexes.map(index=>index+1).join(', ')||'None'}</p><p>Proposal v{result.version} digest <code dir="ltr">{result.proposal_sha256}</code></p><p>No membership was changed.</p></div>}
    {error&&<p role="alert">{error}</p>}
  </section>;
}
