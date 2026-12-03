import {useState} from 'react';
import AgentTestSession from './AgentTestSession';
import ToolGrantsPanel from './ToolGrantsPanel';
import AgentModelAssignment from './AgentModelAssignment';
import AgentKnowledgePolicyPanel from './AgentKnowledgePolicyPanel';
import type {AgentModelBinding, OrgAgent, SkillSummary, ToolGrant} from './api';
import {formatModelAmount} from './budgetAmounts';
import {modelBlockers} from './modelReadiness';
import {workspacePath} from './routes';
import {UiPanel} from './ui/Primitives';
import ActionReadiness from './ui/ActionReadiness';
import './OrganizationPanel.css';

export function modelStatus(enabled: boolean, canManage: boolean, binding: AgentModelBinding | null) {
  if (!enabled) return 'This profile is disabled.';
  if (!canManage) return 'An administrator can check model readiness.';
  if (!binding) return 'Model readiness is unavailable. Refresh to check again.';
  if (!binding.model_profile_id) return 'No model is assigned.';
  const readiness = binding.consultation_readiness;
  if (readiness?.ready) return 'Workspace budget and model setup allow a specialist consultation.';
  if (readiness?.blocker) return modelBlockers[readiness.blocker] ?? 'Check the assigned model and provider connection.';
  return 'A model is assigned. Consultation readiness is unavailable.';
}

function skillStatus(skill: SkillSummary | undefined) {
  if (!skill) return 'Revision unavailable';
  if (skill.active) return skill.active_version ? `Active v${skill.active_version}` : 'Active revision details unavailable';
  if (skill.latest_evaluation_state === 'schema_valid') return `v${skill.latest_version} · Schema checked · Inactive`;
  return `v${skill.latest_version} · Inactive`;
}

export default function AgentConfiguration({workspaceId, agent, binding, skills, grants, canManage, onRefresh}: {
  workspaceId: string; agent: OrgAgent; binding: AgentModelBinding | null;
  skills: SkillSummary[] | null; grants: ToolGrant[] | null; canManage: boolean; onRefresh: () => void;
}) {
  const [editingModel, setEditingModel] = useState(false);
  const settings = workspacePath(workspaceId, 'settings');
  const readiness = binding?.consultation_readiness;
  const assigned = [...new Set(agent.skills)];
  return <div className="ux-agent-detail-grid">
    <UiPanel><h3>Role and capability</h3><p dir="auto">{agent.role}</p><p>Saved profile v{agent.version} · {agent.enabled?"Enabled":"Disabled"}</p><p dir="auto">{agent.capabilities.join(" · ") || "No capabilities declared"}</p><p>Profile capability labels are not execution permissions.</p></UiPanel>
    <UiPanel>
      <h3>Model</h3>
      {binding?.model_id && <p><code dir="ltr">{binding.model_id}</code></p>}
      <p>{modelStatus(agent.enabled, canManage, binding)}</p>
      <ActionReadiness workspaceId={workspaceId} action="assistant_reply" scope={{agent_id: agent.id}} title="New assistant reply readiness"/>
      {readiness?.ready && <p>Maximum reservation per consultation {' '}
        <strong>{formatModelAmount(readiness.max_reservation_microcredits ?? readiness.max_reservation_microusd,
          readiness.reservation_currency)}</strong> · {readiness.output_tokens} output tokens</p>}
      {canManage && <div className="ux-agent-model-actions">
        {binding && !editingModel && <button type="button" onClick={() => setEditingModel(true)}>Change model</button>}
        <a href={settings + (readiness?.blocker?.startsWith('BUDGET_') ? '#model-budget' : '#model-settings')}>
          Open model settings</a>
      </div>}
      {canManage && binding && editingModel && <AgentModelAssignment key={agent.id} workspaceId={workspaceId}
        binding={binding} onCancel={() => setEditingModel(false)} onRefresh={onRefresh}/>}
    </UiPanel>
    <UiPanel>
      <h3>Advisory skills</h3>
      {!assigned.length ? <p>No assigned skills.</p> : skills === null ? <p>Skill registry unavailable.</p> :
        <ul>{assigned.map(slug => {
          const skill = skills.find(item => item.slug === slug);
          return <li key={slug}><strong dir="auto">{slug}</strong>
            <span>{skillStatus(skill)}</span>
            {skill?.active_sha256 && <small><code dir="ltr">{skill.active_sha256}</code></small>}
          </li>;
        })}</ul>}
      <a href={workspacePath(workspaceId, 'team')}>Open Team settings</a>
    </UiPanel>
    <UiPanel>
      <h3>Knowledge</h3>
      <p>Set which sources this Agent may use in conversations.</p>
      <a href={workspacePath(workspaceId, 'knowledge')}>Open Knowledge</a>
      {canManage&&<AgentKnowledgePolicyPanel key={agent.id} workspaceId={workspaceId} agentId={agent.id}/>}
    </UiPanel>
    <UiPanel>
      <h3>Tool access</h3>
      {!canManage ? <p>Only administrators can view tool grants.</p> :
        grants === null ? <p>Tool grants unavailable.</p> : !grants.length ? <p>No grants recorded.</p> :
          <ul>{grants.map(grant => <li key={grant.id}><strong dir="ltr">{grant.tool_key}</strong>
            <span>{grant.status} · {grant.used_calls}/{grant.max_calls} calls used</span></li>)}</ul>}
      {canManage && agent.enabled && <details>
        <summary>Manage this agent’s tool grants</summary>
        <ToolGrantsPanel workspaceId={workspaceId} agents={[agent]} onChange={onRefresh}/>
      </details>}
    </UiPanel>
    <UiPanel><h3>Test session</h3><AgentTestSession workspaceId={workspaceId} agent={agent}/></UiPanel>
    <button className="ux-agent-config-refresh" type="button" onClick={onRefresh}>Refresh configuration</button>
  </div>;
}
