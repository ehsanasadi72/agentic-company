import {useEffect, useRef, useState} from 'react';
import {ActionButton, ActionForm} from './Access';
import {api, ApiError, type AgentModelBinding, type ModelConnection, type ModelProfile} from './api';

export default function AgentModelAssignment({workspaceId, binding, onCancel, onRefresh}: {
  workspaceId: string; binding: AgentModelBinding; onCancel: () => void; onRefresh: () => void;
}) {
  const [connections, setConnections] = useState<ModelConnection[] | null>(null);
  const [connectionId, setConnectionId] = useState('');
  const [connectionError, setConnectionError] = useState('');
  const [saveError, setSaveError] = useState('');
  const [needsRefresh, setNeedsRefresh] = useState(false);
  const [saving, setSaving] = useState(false);
  const inFlight = useRef(false);
  const connection = connections?.find(item => item.id === connectionId);

  useEffect(() => {
    let active = true;
    api.modelConnections(workspaceId).then(rows => {
      if (active) setConnections(rows.filter(row => row.enabled && row.credential_saved));
    }).catch(() => {
      if (active) setConnectionError('Could not load model connections. Refresh configuration to try again.');
    });
    return () => {active = false;};
  }, [workspaceId]);

  async function save(model: ModelProfile | null) {
    if (inFlight.current || needsRefresh || (model ? !connection : !binding.model_profile_id)) return;
    inFlight.current = true;
    setSaving(true);
    setSaveError('');
    try {
      await api.updateAgentModelBinding(workspaceId, binding.agent_id, {
        expected_version: binding.version,
        model_id: model?.id ?? null,
        ...(model && {expected_model_version: model.version, expected_connection_version: model.connection_version}),
      });
      onRefresh();
    } catch (cause) {
      const stale = cause instanceof ApiError && [0, 404, 409].includes(cause.status);
      setNeedsRefresh(stale);
      setSaveError(stale ? 'Refresh configuration to check the saved assignment before trying again.' :
        cause instanceof ApiError ? cause.message : 'Could not save the model assignment.');
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  }

  return <div className="ux-agent-model-assignment">
    {connectionError ? <p role="alert">{connectionError}</p> : connections === null ? <p role="status">Loading model connections…</p> :
      connections.length ? <label>Provider connection <select value={connectionId} disabled={saving || needsRefresh}
        onChange={event => {setConnectionId(event.target.value); setSaveError('');}}>
        <option value="">Choose a connection</option>
        {connections.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label> : <p>No enabled model connections with saved credentials.</p>}
    {connection && <ModelPicker key={connection.id} workspaceId={workspaceId} connection={connection}
      currentModelId={binding.model_profile_id} disabled={saving || needsRefresh} onSave={model => void save(model)}/>}
    {saveError && <p role="alert">{saveError}</p>}
    <div className="ux-agent-model-actions">
      {binding.model_profile_id && <ActionButton permission="manage" type="button" disabled={saving || needsRefresh}
        onClick={() => void save(null)}>Remove model</ActionButton>}
      <button type="button" disabled={saving} onClick={onCancel}>Cancel</button>
    </div>
    {saving && <p role="status">Saving model assignment…</p>}
  </div>;
}

function ModelPicker({workspaceId, connection, currentModelId, disabled, onSave}: {
  workspaceId: string; connection: ModelConnection; currentModelId: string | null; disabled: boolean;
  onSave: (model: ModelProfile) => void;
}) {
  const [models, setModels] = useState<ModelProfile[]>([]);
  const [chosen, setChosen] = useState('');
  const [cursor, setCursor] = useState<string | undefined>();
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const profile = models.find(model => model.id === chosen);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api.modelProfiles(workspaceId, connection.id, cursor).then(page => {
      if (!active) return;
      const available = page.items.filter(model => model.enabled && model.connection_enabled &&
        model.connection_version === connection.version && model.connection_version_at_registration === connection.version);
      setModels(previous => cursor ? [...previous, ...available] : available);
      setNextCursor(page.next_cursor);
    }).catch(() => {
      if (active) setError('Could not load model profiles. Refresh configuration to try again.');
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => {active = false;};
  }, [workspaceId, connection.id, connection.version, cursor]);

  return <ActionForm permission="manage" onSubmit={event => {
    event.preventDefault();
    if (profile && profile.id !== currentModelId && !disabled && !loading) onSave(profile);
  }}>
    {models.length > 0 && <label>Model profile <select value={chosen} disabled={disabled || loading}
      onChange={event => setChosen(event.target.value)}>
      <option value="">Choose a model</option>
      {models.map(model => <option key={model.id} value={model.id}>
        {model.name} ({model.model_id}){model.id === currentModelId ? ' · current' : ''}
      </option>)}
    </select></label>}
    {loading ? <p role="status">Loading model profiles…</p> : error ? <p role="alert">{error}</p> :
      !models.length && !nextCursor && <p>No eligible model profiles on this connection.</p>}
    <div className="ux-agent-model-actions">
      {models.length > 0 && <button type="submit" disabled={disabled || loading || !profile || profile.id === currentModelId}>Save model</button>}
      {nextCursor && !error && <button type="button" disabled={disabled || loading} onClick={() => {
        setLoading(true);
        setCursor(nextCursor);
      }}>Load more models</button>}
    </div>
  </ActionForm>;
}
