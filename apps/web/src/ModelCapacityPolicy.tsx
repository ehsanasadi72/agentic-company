import {useEffect,useRef,useState} from 'react';
import {ActionButton,ActionForm} from './Access';
import {api,type ModelCapacity,type ModelConnection,type ModelProfile} from './api';

export default function ModelCapacityPolicy({workspaceId,model,connection}:{workspaceId:string;model:ModelProfile;connection:ModelConnection}){
  const [capacity,setCapacity]=useState<ModelCapacity|null>(null);
  const [context,setContext]=useState('');const [output,setOutput]=useState('');
  const [source,setSource]=useState<'provider_documented'|'operator_contract'>('provider_documented');
  const [error,setError]=useState('');const [busy,setBusy]=useState(false);const sequence=useRef(0);
  async function load(){const ticket=++sequence.current;try{const value=await api.modelCapacity(workspaceId,connection.id,model.id);
    if(ticket!==sequence.current)return;setCapacity(value);setContext(value.context_tokens===null?'':String(value.context_tokens));
    setOutput(value.output_tokens===null?'':String(value.output_tokens));if(value.source_kind)setSource(value.source_kind);setError('');}
    catch(cause){if(ticket===sequence.current)setError(cause instanceof Error?cause.message:'Unable to load limits');}}
  useEffect(()=>{void load();return()=>{sequence.current++;};},[workspaceId,connection.id,model.id]);
  const contextTokens=Number(context),outputTokens=Number(output);
  const valid=/^[1-9]\d*$/.test(context)&&/^[1-9]\d*$/.test(output)&&Number.isSafeInteger(contextTokens)&&Number.isSafeInteger(outputTokens)&&contextTokens<=10_000_000&&outputTokens<=contextTokens;
  async function save(){if(!capacity||!valid||busy)return;setBusy(true);setError('');
    try{const value=await api.setModelCapacity(workspaceId,connection.id,model.id,{expected_revision:capacity.revision,
      expected_connection_version:connection.version,expected_model_version:model.version,
      context_tokens:contextTokens,output_tokens:outputTokens,source_kind:source});setCapacity(value);}
    catch(cause){setError((cause instanceof Error?cause.message:'Unable to save limits')+' Reload before retrying.');}
    finally{setBusy(false);}}
  return <section aria-label={'Capacity for '+model.name}>
    <p>Enter the provider contract for this model. Agentic Company reserves against the full context limit for each explicit response request. These limits are operator attested; provider billing is not independently verified.</p>
    {error&&<p role="alert">{error} <button type="button" onClick={()=>void load()}>Reload limits</button></p>}
    {!capacity?<p role="status">Loading limits…</p>:<>
      <p>{capacity.configured?`Revision ${capacity.revision} · Context ${capacity.context_tokens} · Output ${capacity.output_tokens}`:'No limits configured.'}</p>
      <ActionForm permission="manage" onSubmit={event=>{event.preventDefault();void save();}}>
        <label>Context token limit<input inputMode="numeric" maxLength={8} value={context} onChange={event=>setContext(event.target.value)} /></label>
        <label>Maximum output tokens<input inputMode="numeric" maxLength={8} value={output} onChange={event=>setOutput(event.target.value)} /></label>
        <label>Limit source<select value={source} onChange={event=>setSource(event.target.value as 'provider_documented'|'operator_contract')}>
          <option value="provider_documented">Provider documentation</option><option value="operator_contract">Operator contract</option>
        </select></label>
        <ActionButton permission="manage" type="submit" disabled={busy||!model.enabled||!connection.enabled||!valid}>Confirm limits</ActionButton>
      </ActionForm>
    </>}
  </section>;
}
