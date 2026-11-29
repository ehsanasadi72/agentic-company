import { useEffect, useRef, useState } from 'react';
import { ActionButton, ActionForm } from './Access';
import { api, type BudgetCurrency, type ModelConnection, type ModelPrice, type ModelProfile } from './api';
import { formatBudgetUsd, formatModelAmount, parseBudgetUsd } from './budgetAmounts';

export default function ModelPricePolicy({workspaceId, model, connection}: {workspaceId:string; model:ModelProfile; connection:ModelConnection}) {
  const [price,setPrice]=useState<ModelPrice | null>(null);
  const [currency,setCurrency]=useState<BudgetCurrency>('USD');
  const [input,setInput]=useState(''); const [output,setOutput]=useState('');
  const [error,setError]=useState(''); const [busy,setBusy]=useState(false);
  const generation=useRef(0);
  const allowCredits = connection.provider_kind === 'nine_router' && model.model_id.startsWith('cx/');
  function updateFields(value: ModelPrice, unit: BudgetCurrency) {
    const inputRate = unit === value.currency ? value.input_microcredits_per_million ?? value.input_microusd_per_million : null;
    const outputRate = unit === value.currency ? value.output_microcredits_per_million ?? value.output_microusd_per_million : null;
    setCurrency(unit);
    setInput(inputRate == null ? '' : formatBudgetUsd(inputRate));
    setOutput(outputRate == null ? '' : formatBudgetUsd(outputRate));
  }
  async function load() {
    const ticket=++generation.current;
    try {const value=await api.modelPrice(workspaceId,connection.id,model.id); if(ticket!==generation.current)return;
      setPrice(value); updateFields(value, value.currency); setError('');
    } catch(cause) {if(ticket===generation.current)setError(cause instanceof Error?cause.message:'Unable to load pricing');}
  }
  useEffect(()=>{void load(); return ()=>{generation.current++;};},[workspaceId,connection.id,model.id]);
  const inputAmount=parseBudgetUsd(input); const outputAmount=parseBudgetUsd(output);
  const label = currency === 'USD' ? 'USD' : 'Codex credits';
  const rateValid = inputAmount !== null && outputAmount !== null && (currency === 'USD' || (inputAmount > 0 && outputAmount > 0));
  async function save() {
    if(!price || !rateValid || busy)return;
    setBusy(true);setError('');
    try {const value=await api.setModelPrice(workspaceId,connection.id,model.id,{expected_revision:price.revision,
      expected_connection_version:connection.version,expected_model_version:model.version,
      ...(currency === 'USD' ? {input_microusd_per_million:inputAmount,output_microusd_per_million:outputAmount}
        : {input_microcredits_per_million:inputAmount,output_microcredits_per_million:outputAmount})});setPrice(value);}
    catch(cause){setError((cause instanceof Error?cause.message:'Unable to save pricing')+' Reload before retrying.');}
    finally{setBusy(false);}
  }
  return <section aria-label={'Pricing for '+model.name}>
    <p>Enter declared rates per million text tokens. Chat reserves an upper estimate using these rates and the confirmed model limits.</p>
    {error && <p role="alert">{error} <button type="button" onClick={()=>void load()}>Reload pricing</button></p>}
    {!price ? <p role="status">Pricing is unavailable or loading.</p> : <>
      <p>{price.configured ? `Revision ${price.revision} · Input ${formatModelAmount(price.input_microcredits_per_million ?? price.input_microusd_per_million, price.currency)} · Output ${formatModelAmount(price.output_microcredits_per_million ?? price.output_microusd_per_million, price.currency)}` : 'No pricing configured.'}</p>
      <ActionForm permission="manage" onSubmit={event=>{event.preventDefault();void save();}}>
        {allowCredits && <label>Pricing currency <select value={currency} disabled={busy} onChange={event => updateFields(price, event.target.value === 'codex_credit' ? 'codex_credit' : 'USD')}>
          <option value="USD">USD</option><option value="codex_credit">Codex credits</option>
        </select></label>}
        <label>Input {label} per million tokens <input inputMode="decimal" value={input} onChange={event=>setInput(event.target.value)} maxLength={15}/></label>
        <label>Output {label} per million tokens <input inputMode="decimal" value={output} onChange={event=>setOutput(event.target.value)} maxLength={15}/></label>
        <ActionButton permission="manage" type="submit" disabled={busy || !model.enabled || !connection.enabled || !rateValid}>Save pricing</ActionButton>
        {input && output && !rateValid && <p>Use amounts up to 1,000,000 with up to six decimal places. Credit rates must be positive.</p>}
      </ActionForm>
    </>}
  </section>;
}
