import { useEffect, useRef, useState } from 'react';
import { ActionButton } from './Access';
import { api, type AgentModelBinding, type ModelConnection, type ModelProfile, type OrgAgent } from './api';

export default function AgentModelBinding({workspaceId, model, connection}: {workspaceId: string; model: ModelProfile; connection: ModelConnection}) {
  const [agents, setAgents] = useState<OrgAgent[]>([]);
  const [selected, setSelected] = useState('');
  const [binding, setBinding] = useState<AgentModelBinding | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const generation = useRef(0);
  useEffect(() => {
    let active = true;
    api.orgAgents(workspaceId).then(rows => {if (active) setAgents(rows);}).catch(cause => {if (active) setError(cause instanceof Error ? cause.message : 'Could not load agents');});
    return () => {active = false; generation.current++;};
  }, [workspaceId]);
  async function selectAgent(id: string) {
    const ticket = ++generation.current;
    setSelected(id); setBinding(null); setError('');
    if (!id) return;
    try {const value = await api.agentModelBinding(workspaceId, id); if (ticket === generation.current) setBinding(value);}
    catch (cause) {if (ticket === generation.current) setError(cause instanceof Error ? cause.message : 'Could not load binding');}
  }
  async function save(assign: boolean) {
    if (!binding || busy) return;
    const agentId = selected;
    setBusy(true); setError('');
    try {
      const value = await api.updateAgentModelBinding(workspaceId, agentId, assign ? {expected_version:binding.version, model_id:model.id,
        expected_model_version:model.version, expected_connection_version:connection.version} : {expected_version:binding.version, model_id:null});
      if (agentId === selected) setBinding(value);
    } catch (cause) {setError((cause instanceof Error ? cause.message : 'Could not save binding') + ' Reload the agent selection and try again.');}
    finally {setBusy(false);}
  }
  return <div>
    <p>Assign this model to an Agent. The request screen checks its setup and budget before a run.</p>
    <label>Agent <select value={selected} disabled={busy} onChange={event => void selectAgent(event.target.value)}>
      <option value="">Choose an Agent</option>{agents.map(agent => <option key={agent.id} value={agent.id}>{agent.name}{agent.enabled ? '' : ' (disabled)'}</option>)}
    </select></label>
    {binding && <p>{binding.model_profile_id === model.id ? 'This model is selected.' : binding.model_profile_id ? 'Another model is selected; assigning this one will replace it.' : 'No registered model is selected.'}</p>}
    {binding && <ActionButton permission="manage" type="button" disabled={busy || !model.enabled || !connection.enabled || binding.model_profile_id === model.id} onClick={() => void save(true)}>Assign model</ActionButton>}
    {binding?.model_profile_id === model.id && <ActionButton permission="manage" type="button" disabled={busy} onClick={() => void save(false)}>Remove selection</ActionButton>}
    {error && <p role="alert">{error}</p>}
  </div>;
}
