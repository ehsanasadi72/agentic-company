import { ActionButton, ActionForm, useAccess } from './Access';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { api, type OrgAgent, type OrgTeam, type OrgTemplate, type OrgTemplatePreview, type OrgRelation, type OrgCollaboration, type Mission, type SkillSummary, type WorkInboxSummary } from './api';
import SkillBuilderPanel from './SkillBuilderPanel';
import ToolGrantsPanel from './ToolGrantsPanel';
import { agentConfigurationPath, agentPath, newAgentConversationPath, workspacePath } from './routes';
import ActionReadiness from './ui/ActionReadiness';
import TeamStructureExplorer from './TeamStructureExplorer';
import TeamCollaboration from './TeamCollaboration';
import TeamTemplateFiles from './TeamTemplateFiles';
import TeamTemplateUpgrade from './TeamTemplateUpgrade';
import {AgentWorkSummary, WorkSummaryBody} from './ui/WorkSummary';
import {workSummaryScopeLabel} from './workInboxPresentation';
import './OrganizationPanel.css';

function AgentResponseReadiness({workspaceId, agentId}: {workspaceId: string; agentId: string}) {
    const [expanded, setExpanded] = useState(false);
    return <details onToggle={event => setExpanded(event.currentTarget.open)}>
        <summary>Check current response readiness</summary>
        {expanded && <ActionReadiness workspaceId={workspaceId} action="assistant_reply" scope={{agent_id: agentId}}/>}
    </details>;
}

export default function OrganizationPanel({ workspaceId, navigate }: {
    workspaceId: string;
    navigate: (path: string) => void;
}) {
    const canManage = useAccess()?.manage === true;
    const [templates, setTemplates] = useState<OrgTemplate[]>([]);
    const [review, setReview] = useState<{ workspaceId: string; plan: OrgTemplatePreview } | null>(null);
    const templatePreview = review?.workspaceId === workspaceId ? review.plan : null;
    const previewHeading = useRef<HTMLHeadingElement>(null);
    const [agents, setAgents] = useState<OrgAgent[]>([]);
    const [teams, setTeams] = useState<OrgTeam[]>([]);
    const [relations, setRelations] = useState<OrgRelation[]>([]);
    const [requests, setRequests] = useState<OrgCollaboration[]>([]);
    const [missions, setMissions] = useState<Mission[]>([]);
    const [availableSkills, setAvailableSkills] = useState<SkillSummary[]>([]);
    const [agentWorkSummary, setAgentWorkSummary] = useState<WorkInboxSummary | null>(null);
    const [agentWorkLoading, setAgentWorkLoading] = useState(true);
    const [loaded, setLoaded] = useState(false);
    const [agentSkill, setAgentSkill] = useState('');
    const [advanced, setAdvanced] = useState(false);
    const [showDirectory, setShowDirectory] = useState(true);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [agentName, setAgentName] = useState('');
    const [agentRole, setAgentRole] = useState('');
    const [source, setSource] = useState('');
    const [target, setTarget] = useState('');
    const [relationKind, setRelationKind] = useState<OrgRelation['kind']>('consults');
    const [ownerMission, setOwnerMission] = useState('');
    const [ownerAgent, setOwnerAgent] = useState('');
    const [collabKind, setCollabKind] = useState<OrgCollaboration['kind']>('consult');
    const [autoSpecialist, setAutoSpecialist] = useState(true);
    const [capability, setCapability] = useState('research');
    const [collabPurpose, setCollabPurpose] = useState('');
    const [collabExpected, setCollabExpected] = useState('');
    const refreshSequence = useRef(0);
    async function refresh() {
        const sequence = ++refreshSequence.current;
        setAgentWorkLoading(true);
        setAgentWorkSummary(null);
        try {
            void api.workInbox(workspaceId, undefined, {owner: 'agent'}, true).then(page => {
                if (sequence === refreshSequence.current) {
                    setAgentWorkSummary(page.summary ?? null);
                    setAgentWorkLoading(false);
                }
            }).catch(() => {
                if (sequence === refreshSequence.current) {
                    setAgentWorkSummary(null);
                    setAgentWorkLoading(false);
                }
            });
            const [nextTemplates, nextAgents, nextTeams, nextRelations, nextRequests, nextMissions, nextSkills] = await Promise.all([
                api.orgTemplates(workspaceId), api.orgAgents(workspaceId), api.orgTeams(workspaceId),
                api.orgRelations(workspaceId), api.orgCollaborations(workspaceId), api.missions(workspaceId),
                api.skills(workspaceId),
            ]);
            if (sequence !== refreshSequence.current)
                return;
            setTemplates(nextTemplates);
            setAgents(nextAgents);
            setTeams(nextTeams);
            setRelations(nextRelations);
            setRequests(nextRequests);
            setMissions(nextMissions);
            setAvailableSkills(nextSkills);
            setLoaded(true);
            setError(null);
        }
        catch (err) {
            if (sequence !== refreshSequence.current)
                return;
            setAgentWorkLoading(false);
            setError(err instanceof Error ? err.message : 'Could not load organization');
        }
    }
    useEffect(() => {
        void refresh();
        return () => { refreshSequence.current++; };
    }, [workspaceId]);
    useEffect(() => {
        if (templatePreview) previewHeading.current?.focus();
    }, [templatePreview]);
    async function reviewTemplate(templateId: string, teamId?: string) {
        if (busy) return;
        setBusy(true);
        setError(null);
        setReview(null);
        try {
            const plan = await api.orgPreviewTemplate(workspaceId, templateId, teamId);
            setReview({ workspaceId, plan });
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Could not preview template');
        }
        finally {
            setBusy(false);
        }
    }
    async function act(action: () => Promise<unknown>) {
        if (busy)
            return;
        setBusy(true);
        setError(null);
        try {
            await action();
            await refresh();
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Operation failed');
        }
        finally {
            setBusy(false);
        }
    }
    function labelFor(id: string) {
        return agents.find(a => a.id === id)?.name ?? id.slice(0, 8);
    }
    const choices = agents.filter(agent => agent.enabled);
    const fromId = source || choices[0]?.id || '';
    const toId = target || choices[1]?.id || '';
    const currentMission = ownerMission || missions[0]?.id || '';
    const currentOwnerAgent = ownerAgent || choices[0]?.id || '';
    return (<section className="organization-panel" aria-label="AI organization">
      <div className="organization-heading">
        <div>
          <h2>Team and collaboration</h2>
        </div>
        <div className="organization-actions">
          <button type="button" onClick={() => { void refresh(); }}>Refresh activity</button>
          <button type="button" aria-expanded={advanced} onClick={() => { setAdvanced(v => !v); }}>{advanced ? 'Hide options' : 'Customize'}</button>
        </div>
      </div>
      {error && <p role="alert" className="organization-error">{error}</p>}
      {<button type="button" className="ux-team-directory-toggle" aria-expanded={showDirectory} onClick={() => setShowDirectory(value => !value)}>{showDirectory ? 'Hide profile cards' : 'Browse profile cards'}</button>}
      {(showDirectory) && <section className="organization-directory" aria-labelledby="agent-directory-heading">
        <div className="organization-directory-heading"><div><h3 id="agent-directory-heading">Agent profiles</h3>
          <p>See every profile, including disabled profiles and profiles not assigned to a team.</p></div>
          {loaded && <span>{agents.length} profiles</span>}</div>
        {agentWorkSummary && <details className="organization-agent-work-overview">
          <summary><span>Agent-owned work</span><small>{workSummaryScopeLabel(agentWorkSummary)}</small></summary>
          <WorkSummaryBody summary={agentWorkSummary}/>
        </details>}
        {!agentWorkSummary && !agentWorkLoading && <p className="organization-note">Agent-owned work activity could not be confirmed for this identity.</p>}
        {!loaded && !error && <p role="status">Loading profiles…</p>}
        {!loaded && error && <p>Profiles are unavailable. Refresh activity to try again.</p>}
        {loaded && error && <p role="status">Showing the last loaded profiles; information may be out of date.</p>}
        {loaded && !agents.length && <p>No Agent profiles have been created. <a href={workspacePath(workspaceId,"tasks")}>Continue with manual Work</a> or create a profile when needed.</p>}
        <div className="organization-agent-grid">{agents.map(agent => {
                const memberships = teams.filter(team => team.member_ids.includes(agent.id));
                const chatPath = newAgentConversationPath(workspaceId, agent.id);
                return <article className="organization-agent-card" key={agent.id}>
            <div className="organization-agent-card-top"><span><strong><a href={agentPath(workspaceId, agent.id)} onClick={event => { if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
                    event.preventDefault();
                    navigate(agentPath(workspaceId, agent.id));
                } }}>{agent.name}</a></strong><small>{agent.role}</small></span>
              <span className="organization-agent-state">{agent.enabled ? 'Profile enabled' : 'Profile disabled'}</span></div>
            <p dir="auto">{agent.capabilities.length?agent.capabilities.join(" · "):"No capabilities declared"}</p>
            {agent.enabled && <AgentResponseReadiness workspaceId={workspaceId} agentId={agent.id}/>}
            <AgentWorkSummary summary={agentWorkSummary} agentId={agent.id} loading={agentWorkLoading}/>
            <div className="organization-agent-actions">{agent.enabled && <a href={chatPath} onClick={event => { if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
                    event.preventDefault();
                    navigate(chatPath);
                } }}>Start a conversation →</a>}
              {canManage && <a href={agentConfigurationPath(workspaceId, agent.id)} onClick={event => {
                if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
                  event.preventDefault(); navigate(agentConfigurationPath(workspaceId, agent.id));
                }
              }}>Check model and budget</a>}
              <details><summary>View profile</summary>
            <dl><div><dt>Team</dt><dd>{memberships.length ? memberships.map(t => t.name).join(', ') : 'Not assigned to a team'}</dd></div>
              <div><dt>Capabilities</dt><dd>{agent.capabilities.length ? agent.capabilities.join(', ') : 'None recorded'}</dd></div>
              <div><dt>Advisory skills</dt><dd>{agent.skills.length ? <ul>{agent.skills.map(slug => {
                            const skill = availableSkills.find(item => item.slug === slug);
                            return <li key={slug}>{slug} — {skill ? (skill.active ? 'active' : 'inactive') : 'not found'}</li>;
                        })}</ul> : 'None assigned'}</dd></div>
              <div><dt>Model profile</dt><dd>{agent.model_profile || 'Not assigned'}</dd></div></dl>
            <p className="organization-note">A profile or model label does not confirm a running Agent or model connection.</p></details></div>
          </article>;
            })}</div>
      </section>}
      {loaded && agents.length > 0 && <details><summary>Explore configured team structure</summary><p>Configured relationships are not recorded execution or collaboration.</p><TeamStructureExplorer workspaceId={workspaceId} agents={agents} teams={teams} relations={relations} stale={!!error} navigate={navigate}/></details>}
      {loaded && agents.length > 0 && <TeamCollaboration workspaceId={workspaceId} agents={agents} relations={relations} requests={requests} navigate={navigate}/>}
      {!teams.length && <div className="organization-templates">
        {templates.filter(t => t.builtin).map(template => (<ActionButton permission="manage" type="button" key={template.id} disabled={busy} onClick={() => void reviewTemplate(template.id)}>
            <strong>{template.definition.name}</strong>
            <small>{template.definition.roles.length
                    ? template.definition.roles.map(r => r.title).join(' · ')
                    : 'Empty structure, add roles when needed'}</small>
            <span>Preview template</span>
          </ActionButton>))}
      </div>}
      {templatePreview && <section className="organization-section" aria-labelledby="organization-template-review">
        <h3 ref={previewHeading} tabIndex={-1} id="organization-template-review">Review {templatePreview.team_name}</h3>
        {templatePreview.upgrade
          ? <TeamTemplateUpgrade review={templatePreview.upgrade} version={templatePreview.version}/>
          : <p>Template version {templatePreview.version}. {templatePreview.agents.length} Agent profiles and {templatePreview.relations.length} relationships.</p>}
        {templatePreview.agents.length > 0 && <ul>{templatePreview.agents.map(agent => <li key={agent.key}>
          <strong>{agent.name}</strong>
          {agent.capabilities.length > 0 && <p>Declared capabilities: {agent.capabilities.join(', ')}</p>}
          {agent.suggested_guidance && <p>{agent.suggested_guidance}</p>}
          {agent.suggested_model_preset && <p>Suggested model preset: {agent.suggested_model_preset.replaceAll('_', ' ')}</p>}
          {agent.setup_required && <><p>Setup required before execution:</p><ul>{agent.setup_required.map(item => <li key={item}>{item}</li>)}</ul></>}
        </li>)}</ul>}
        {templatePreview.relations.length > 0 && <details><summary>Review relationships</summary>
          <ul>{templatePreview.relations.map(edge => <li key={`${edge.source}:${edge.kind}:${edge.target}`}>
            {templatePreview.agents.find(agent => agent.key === edge.source)?.title} {edge.kind.replaceAll('_', ' ')} {templatePreview.agents.find(agent => agent.key === edge.target)?.title}
          </li>)}</ul>
        </details>}
        {templatePreview.conflicts.length > 0 && <ul className="organization-error">{templatePreview.conflicts.map(conflict => <li key={conflict}>{conflict}</li>)}</ul>}
        <div className="organization-form">
          <ActionButton permission="manage" type="button" disabled={busy || templatePreview.conflicts.length > 0} onClick={() => void act(async () => {
              await api.orgApplyTemplate(workspaceId, templatePreview.template_id, templatePreview.plan_sha256,
                  templatePreview.upgrade?.team_id);
              setReview(null);
          })}>{templatePreview.upgrade ? 'Apply reviewed upgrade' : 'Create reviewed team'}</ActionButton>
          <button type="button" disabled={busy} onClick={() => setReview(null)}>Close preview</button>
        </div>
      </section>}
      {advanced && <>
        <div className="organization-customize"><h3>Customize your team</h3><p>Open the area you need. Profiles, permissions and collaboration records stay separate.</p>
        {canManage && <details className="organization-settings-group"><summary>Tool access</summary><ToolGrantsPanel key={workspaceId} workspaceId={workspaceId} agents={agents}/></details>}
        <details className="organization-settings-group"><summary>Teams and Agent profiles</summary><div className="organization-section">
          <h3>Grow your organization</h3>
          <div className="organization-templates compact">
            {templates.map(template => <ActionButton permission="manage" key={template.id} type="button" disabled={busy} onClick={() => void reviewTemplate(template.id)}>
              <strong>{template.definition.name}</strong><span>Preview team{template.version ? ` · version ${template.version}` : ''}</span>
            </ActionButton>)}
          </div>
          <TeamTemplateFiles workspaceId={workspaceId} templates={templates} onSaved={refresh}/>
          {teams.map(team => {
              const origin = team.template;
              if (!origin) return null;
              const newer = templates.filter(template => !template.builtin
                  && template.definition.name === origin.name && (template.version ?? 0) > origin.version);
              if (!newer.length) return null;
              return <details key={team.id} className="organization-settings-group">
                <summary>Upgrade {team.name}</summary>
                <div className="organization-form">
                  {newer.map(template => <ActionButton key={template.id} permission="manage" type="button"
                    disabled={busy} onClick={() => void reviewTemplate(template.id, team.id)}>
                    Review version {template.version}
                  </ActionButton>)}
                </div>
              </details>;
          })}
          <ActionForm permission="manage" className="organization-form" onSubmit={(event: FormEvent) => {
                event.preventDefault();
                void act(async () => { await api.orgCreateAgent(workspaceId, agentName.trim(), agentRole.trim(), agentSkill ? [agentSkill] : []); setAgentName(''); setAgentRole(''); });
            }}>
            <label>New Agent profile <input required minLength={2} maxLength={120} value={agentName} onChange={e => setAgentName(e.target.value)} placeholder="Agent name"/></label>
            <label>Specialty <input required minLength={2} maxLength={120} value={agentRole} onChange={e => setAgentRole(e.target.value)} placeholder="Researcher, QA, DevOps…"/></label>
            <label>Optional active advice skill <select value={agentSkill} onChange={e => setAgentSkill(e.target.value)}>
              <option value="">No skill</option>
              {availableSkills.filter(skill => skill.active).map(skill => <option key={skill.slug} value={skill.slug}>{skill.slug}</option>)}
            </select></label>
            <ActionButton permission="manage" type="submit" disabled={busy || agentName.trim().length < 2 || agentRole.trim().length < 2}>Create Agent profile</ActionButton>
          </ActionForm>
        </div></details>
        {choices.length > 1 && <details className="organization-settings-group"><summary>Agent relationships</summary><div className="organization-section">
          <h3>Configure relationships</h3>
          <div className="organization-form">
            <label>From <select value={fromId} onChange={e => setSource(e.target.value)}>
              {choices.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select></label>
            <label>To <select value={toId} onChange={e => setTarget(e.target.value)}>
              {choices.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select></label>
            <label>Relationship <select value={relationKind} onChange={e => setRelationKind(e.target.value as OrgRelation['kind'])}>
              {(['reports_to', 'consults', 'delegates_to', 'escalates_to', 'reviews_for', 'peers'] as const)
                    .map(kind => <option key={kind} value={kind}>{kind.replaceAll('_', ' ')}</option>)}
            </select></label>
            <ActionButton permission="manage" type="button" disabled={busy || fromId === toId} onClick={() => void act(() => api.orgAddRelation(workspaceId, fromId, toId, relationKind))}>Add relation</ActionButton>
          </div>
          {relations.map(relation => <div key={relation.id} className="organization-relation">
            <small>{labelFor(relation.source_id)} → {relation.kind.replaceAll('_', ' ')} → {labelFor(relation.target_id)}</small>
            <ActionButton permission="manage" type="button" disabled={busy} onClick={() => void act(() => api.orgRemoveRelation(workspaceId, relation.id))}>Remove</ActionButton>
          </div>)}
        </div></details>}
        {choices.length > 0 && missions.length > 0 && <details className="organization-settings-group"><summary>Mission accountability</summary><div className="organization-section">
          <h3>Assign mission accountability</h3>
          <div className="organization-form">
            <label>Mission <select value={currentMission} onChange={e => setOwnerMission(e.target.value)}>
              {missions.map(m => <option key={m.id} value={m.id}>{m.objective.slice(0, 55)}</option>)}
            </select></label>
            <label>Owner <select value={currentOwnerAgent} onChange={e => setOwnerAgent(e.target.value)}>
              {choices.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select></label>
            <ActionButton permission="manage" type="button" disabled={busy} onClick={() => void act(() => api.orgAssignMission(workspaceId, currentMission, currentOwnerAgent))}>
              Assign owner
            </ActionButton>
          </div>
          <p className="organization-note">Changes of an existing owner require an accepted handoff, not an arbitrary reassignment.</p>
        </div></details>}
        {choices.length > 1 && <details className="organization-settings-group"><summary>Collaboration requests</summary><div className="organization-section">
          <h3>Collaborate with another Agent profile</h3>
          <p className="organization-note">Consultations run through an independent specialist worker when a model is configured. Other requests require explicit responses; no silent ownership transfer.</p>
          <div className="organization-form">
            <label>Type <select value={collabKind} onChange={e => setCollabKind(e.target.value as OrgCollaboration['kind'])}>
              {(['consult', 'delegate', 'handoff', 'escalate', 'report'] as const)
                    .map(kind => <option key={kind} value={kind}>{kind}</option>)}
            </select></label>
            <label>Requesting Agent <select aria-label="Requesting Agent" value={fromId} onChange={e => setSource(e.target.value)}>
              {choices.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select></label>
            {collabKind === 'consult' && (<label className="organization-auto-label">
                <input type="checkbox" checked={autoSpecialist} onChange={e => setAutoSpecialist(e.target.checked)}/>
                Find a specialist automatically
              </label>)}
            {collabKind === 'consult' && autoSpecialist ? (<label>Required capability <input aria-label="Required capability" value={capability} maxLength={60} onChange={e => setCapability(e.target.value)} placeholder="research, debugging, php…"/></label>) : (<label>Recipient <select aria-label="Recipient" value={toId} onChange={e => setTarget(e.target.value)}>
                {choices.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
              </select></label>)}
            <label>Purpose <input value={collabPurpose} maxLength={800} onChange={e => setCollabPurpose(e.target.value)} placeholder="Describe the blocker or question"/></label>
            <label>Expected result <input value={collabExpected} maxLength={800} onChange={e => setCollabExpected(e.target.value)} placeholder="What should the specialist return?"/></label>
            <ActionButton permission="edit" type="button" disabled={busy ||
                    (collabKind === 'consult' && autoSpecialist
                        ? !/^[a-zA-Z][a-zA-Z0-9_.:-]{1,59}$/.test(capability.trim())
                        : fromId === toId) ||
                    collabPurpose.trim().length < 10 || collabExpected.trim().length < 10 ||
                    (collabKind === 'handoff' && !currentMission)} onClick={() => void act(() => collabKind === 'consult' && autoSpecialist
                    ? api.orgAutoConsult(workspaceId, fromId, [capability.trim()], collabPurpose.trim(), collabExpected.trim(), currentMission || null)
                    : api.orgCreateCollaboration(workspaceId, fromId, toId, collabKind, collabPurpose.trim(), collabExpected.trim(), collabKind === 'handoff' ? currentMission : null))}>Create request</ActionButton>
          </div>
        </div></details>}
        <details className="organization-settings-group"><summary>Skills</summary><div className="organization-section">
          <SkillBuilderPanel workspaceId={workspaceId} onSkillsChange={() => { void api.skills(workspaceId).then(setAvailableSkills); }}/>
        </div></details></div>
      </>}
      {false}
    </section>);
}
