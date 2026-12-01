import { useCallback, useEffect, useRef, useState } from 'react';
import { useAccess } from './Access';
import { api, type ConversationReadiness } from './api';
import { readContextVersion } from './pendingReads';
import { createReadinessGuard, type ReadinessScope, type ReadinessSnapshot } from './readinessSnapshot';
import { workspacePath } from './routes';
import {formatModelAmount} from './budgetAmounts';
import ActionReadiness from './ui/ActionReadiness';

export default function ConversationReadiness({workspaceId, conversationId}: {workspaceId:string; conversationId:string}) {
  const access = useAccess();
  const [snapshot,setSnapshot]=useState<ReadinessSnapshot<ConversationReadiness> | null>(null);
  const guard = useRef(createReadinessGuard()).current;
  const context = readContextVersion();
  const scope = useRef<ReadinessScope>({workspaceId, conversationId, access, context});
  scope.current = {workspaceId, conversationId, access, context};
  guard.observe(scope.current);
  const currentScope = useCallback(() => ({...scope.current, context: readContextVersion()}), []);
  const load = useCallback(async () => {
    const requestScope = currentScope();
    guard.invalidate();
    setSnapshot(null);
    if (!requestScope.access) return;
    const request = guard.begin(requestScope);
    try {
      const data = await api.conversationReadiness(requestScope.workspaceId, requestScope.conversationId);
      if (guard.current(request, currentScope())) setSnapshot({request, data, error: ''});
    } catch (cause) {
      if (guard.current(request, currentScope())) setSnapshot({request, data: null,
        error: cause instanceof Error ? cause.message : 'Unable to check setup'});
    }
  }, [guard, currentScope]);
  useEffect(() => {
    void load();
    return () => guard.invalidate();
  }, [workspaceId, conversationId, access, context, guard, load]);
  useEffect(() => {
    const invalidate = () => { guard.invalidate(); setSnapshot(null); };
    window.addEventListener('agentic_company:permissions-refresh', invalidate);
    window.addEventListener('agentic_company:session-expired', invalidate);
    return () => {
      guard.invalidate();
      window.removeEventListener('agentic_company:permissions-refresh', invalidate);
      window.removeEventListener('agentic_company:session-expired', invalidate);
    };
  }, [guard]);
  const current = guard.current(snapshot?.request, currentScope()) ? snapshot : null;
  const data = current?.data ?? null;
  const error = current?.error ?? '';
  const reservation = data?.max_reservation_microcredits ?? data?.max_reservation_microusd;
  if (!access) return <p role="status">Setup is unavailable while workspace access is being checked.</p>;
  return <div>
    <ActionReadiness workspaceId={workspaceId} action="assistant_reply" scope={{conversation_id: conversationId}} title="Assistant action readiness"/>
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
    <button type="button" disabled={!current} onClick={()=>void load()}>Refresh setup</button>
  </div>;
}
