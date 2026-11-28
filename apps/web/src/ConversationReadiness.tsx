import { useEffect, useRef, useState } from 'react';
import { api, type ConversationReadiness } from './api';
import { workspacePath } from './routes';
import {formatModelAmount} from './budgetAmounts';

export default function ConversationReadiness({workspaceId, conversationId}: {workspaceId:string; conversationId:string}) {
  const [data,setData]=useState<ConversationReadiness | null>(null);
  const [error,setError]=useState('');
  const sequence=useRef(0);
  async function load() {
    const ticket=++sequence.current;
    try {const result=await api.conversationReadiness(workspaceId,conversationId);if(ticket===sequence.current){setData(result);setError('');}}
    catch(cause){if(ticket===sequence.current)setError(cause instanceof Error?cause.message:'Unable to check setup');}
  }
  useEffect(()=>{void load();return()=>{sequence.current++;};},[workspaceId,conversationId]);
  const reservation = data?.max_reservation_microcredits ?? data?.max_reservation_microusd;
  return <div>
    {error && <p role="alert">{error}</p>}
    {!data ? <p role="status">{error ? 'Setup is unavailable.' : 'Checking setup…'}</p> : !data.details_available ?
      <p>{data.ready&&reservation!=null?`A response can be queued with up to ${formatModelAmount(reservation, data.reservation_currency)} reserved. Limits and rates are operator declared.`:'Agent responses are unavailable. Ask a workspace administrator to review model setup.'}</p> : <>
      <ul>
        <li>{data.agent==='enabled'?'Agent selected and enabled.':data.agent==='not_selected'?'No Agent selected for this conversation.':'Agent unavailable or disabled.'}</li>
        <li>{data.model==='enabled'?'Model selected.':data.model==='disabled'?'Selected model is disabled.':'No model selected.'}</li>
        <li>{data.connection==='enabled'?'Connection configured; connectivity is not verified.':data.connection==='disabled'?'Connection is disabled.':'No connection configured.'}</li>
        <li>{data.declared_pricing?'Token pricing declared; it has not been verified.':'No token pricing declared.'}</li>
        <li>{data.budget==='has_remaining_balance'?'A budget has a remaining balance; the cost of this request is not verified.':data.budget==='exhausted'?'The budget has no remaining balance.':'No budget configured.'}</li>
        <li>{data.operator_attested_limits?'Model limits have been confirmed by an operator; provider enforcement is not independently verified.':'No operator-attested model limits configured.'}</li>
        <li>{data.ready&&reservation!=null?`A response can be queued with up to ${formatModelAmount(reservation, data.reservation_currency)} reserved.`:'Agent response execution is unavailable until setup and budget are complete.'}</li>
      </ul>
      <a href={workspacePath(workspaceId,'settings')}>Open model settings</a>
    </>}
    <button type="button" onClick={()=>void load()}>Refresh setup</button>
  </div>;
}
