import { useEffect, useState } from 'react';
import { ActionButton, useAccess } from './Access';
import { api, type MissionPlanQuote, type OrgAgent } from './api';
import { formatModelAmount } from './budgetAmounts';

export default function PlanModelRequest<T extends MissionPlanQuote>({
  workspaceId, fetchQuote, onConfirm, busy, confirmLabel,
}: {
  workspaceId: string; fetchQuote: (agentId: string) => Promise<T>;
  onConfirm: (quote: T, requestKey: string) => Promise<void>; busy: boolean; confirmLabel: string;
}) {
  const canEdit = useAccess()?.edit;
  const [agents, setAgents] = useState<OrgAgent[] | null>(null);
  const [agentId, setAgentId] = useState('');
  const [quote, setQuote] = useState<{ data: T; requestKey: string } | null>(null);
  const [error, setError] = useState('');
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    if (!canEdit) return;
    let active = true;
    void api.orgAgents(workspaceId).then(items => {
      if (active) setAgents(items.filter(agent => agent.enabled));
    }, cause => {
      if (active) setError(cause instanceof Error ? cause.message : 'Unable to load Agents.');
    });
    return () => { active = false; };
  }, [workspaceId, canEdit, refresh]);
  useEffect(() => {
    if (!canEdit || !agentId) return;
    let active = true;
    void fetchQuote(agentId).then(data => {
      if (active) setQuote({ data, requestKey: crypto.randomUUID() });
    }, cause => {
      if (active) setError(cause instanceof Error ? cause.message : 'Unable to get the model estimate.');
    });
    return () => { active = false; };
  }, [fetchQuote, canEdit, agentId, refresh]);
  if (!canEdit) return null;
  const currentQuote = quote?.data.agent_id === agentId ? quote : null;
  return <section className="mission-plan-request" aria-label="Request a plan">
    <label>Planning Agent
      <select value={agentId} disabled={busy || !agents?.length} onChange={event => {
        setQuote(null); setError(''); setAgentId(event.target.value);
      }}>
        <option value="">Choose an Agent</option>
        {agents?.map(agent => <option key={agent.id} value={agent.id}>{agent.name}</option>)}
      </select>
    </label>
    {agents?.length === 0 && <p>Enable an Agent with a configured model to draft a plan.</p>}
    {currentQuote && <p role="status">Maximum reservation from {currentQuote.data.project_id ? 'Workspace and Project budgets' : 'the Workspace budget'} <strong>{formatModelAmount(currentQuote.data.maximum_reservation, currentQuote.data.currency)}</strong></p>}
    {agentId && !currentQuote && !error && <p role="status">Checking model and budget…</p>}
    {error && <p className="mission-error" role="alert">{error}</p>}
    {currentQuote && <ActionButton permission="edit" type="button" className="mission-approve" disabled={busy}
      onClick={() => { void onConfirm(currentQuote.data, currentQuote.requestKey); }}>
      {busy ? 'Requesting…' : confirmLabel}
    </ActionButton>}
    {(error || currentQuote) && <button type="button" className="text-button" disabled={busy} onClick={() => {
      setQuote(null); setError(''); setRefresh(value => value + 1);
    }}>{agentId ? 'Refresh estimate' : 'Reload Agents'}</button>}
  </section>;
}
