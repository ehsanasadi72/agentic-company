import ReviewInbox from './ReviewInbox';
import SkillImprovements from './SkillImprovements';
import ProcessImprovements from './ProcessImprovements';
import SetupGuide from './SetupGuide';
import { ActionButton } from './Access';
import { lazy, Suspense, useEffect, useRef, useState, type MouseEvent } from 'react';
import type { Blueprint, ProjectContext, Workspace } from './api';
import type { Route, WorkspaceTab } from './routes';
import { conversationPath, inboxAttentionPath, manualTaskPath, taskAssistantPath, workspaceAssistantPath, workspacePath } from './routes';
import {useLinkedSection} from './useLinkedSection';
import { useMissions } from './useMissions';
import { hasSpaNavigation } from './useRoute';
import DirectorPanel from './DirectorPanel';
import MissionsPanel from './MissionsPanel';
import ManualTasks from './ManualTasks';
import WorkspaceDashboard from './WorkspaceDashboard';
import { workspaceSections } from './workspaceNavigation';
import { Icon } from './ui/Icon';
import ChunkBoundary from './ui/ChunkBoundary';
import {emptyAttachmentDraft} from './ConversationAttachments';
import type { WorkPosition } from './WorkInbox';
import {readContextVersion} from './pendingReads';
const OrganizationPanel = lazy(() => import('./OrganizationPanel'));
const AgentDetail = lazy(() => import('./AgentDetail'));
const SourcesPanel = lazy(() => import('./SourcesPanel'));
const ModelConnections = lazy(() => import('./ModelConnections'));
const WorkspaceAdministration = lazy(() => import('./WorkspaceAdministration'));
const WorkspaceVersionControl = lazy(() => import('./WorkspaceVersionControl'));
const McpServers = lazy(() => import('./McpServers'));
const KnowledgePanel = lazy(() => import('./KnowledgePanel'));
const ProjectsPanel = lazy(() => import('./ProjectsPanel'));
const GoalsPanel = lazy(() => import('./GoalsPanel'));
const RoutinePanel = lazy(() => import('./RoutinePanel'));
const WorkspaceLifecycle = lazy(() => import('./WorkspaceLifecycle'));
const WorkInbox = lazy(() => import('./WorkInbox'));
const ConversationsPanel = lazy(() => import('./ConversationsPanel'));
export default function WorkspaceView({ workspace, blueprint, identityId, route, navigate, onWorkspaceChange }: {
    workspace: Workspace;
    blueprint?: Blueprint;
    identityId: string;
    route: Extract<Route, {
        screen: 'workspace';
    }>;
    navigate: (path: string) => void;
    onWorkspaceChange: (workspace: Workspace) => void;
}) {
    const store = useMissions(workspace.id);
    const [objective, setObjective] = useState('');
    const [assistantDraft, setAssistantDraft] = useState('');
    const [assistantProject, setAssistantProject] = useState<ProjectContext | null>(null);
    const [draftFiles, setDraftFiles] = useState(emptyAttachmentDraft);
    const [taskListVersion, setTaskListVersion] = useState(0);
    const heading = useRef<HTMLHeadingElement>(null);
    const workPosition = useRef<WorkPosition | null>(null);
    const returned=workPosition.current;
    const workReturn=returned && returned.context===readContextVersion() && returned.id===route.taskId && (returned.scope===identityId+':'+workspace.id || returned.scope===identityId+':'+workspace.id+':attention') ? returned.returnPath : undefined;
    const routeKey = [workspace.id, route.tab, route.newTask, route.newConversation, route.taskAssistant, route.missionId, route.taskId, route.projectId, route.goalId, route.agentId, route.agentView, route.sourceId, route.sourceRevision, route.improvementId, route.inboxView].join(':');
    const previousRoute = useRef(routeKey);
    useLinkedSection('repository-setup', route.tab === 'settings', workspace.id);
    useEffect(() => {
        const changed = previousRoute.current !== routeKey;
        previousRoute.current = routeKey;
        if (window.location.hash || (!changed && !hasSpaNavigation()))
            return;
        const frame = window.requestAnimationFrame(() => heading.current?.focus({preventScroll: true}));
        return () => window.cancelAnimationFrame(frame);
    }, [routeKey]);
    const go = (tab: WorkspaceTab, missionId?: string) => navigate(workspacePath(workspace.id, tab, missionId));
    const selectedMission = store.missions.find(m => m.id === route.missionId);
    const isNew = route.tab === 'missions' && route.missionId === 'new';
    const detail = route.tab === 'missions' && !!route.missionId && !isNew;
    const fromReview = detail && new URLSearchParams(window.location.search).has('review');
    const title = route.newTask ? 'Create a task' : route.taskId ? 'Task details' : route.projectId ? 'Project details' : route.goalId ? 'Goal details' : route.sourceId ? 'Knowledge source' : route.agentView ? 'Agent configuration' : route.agentId ? 'Agent profile' : isNew ? 'Start a mission' : detail ? 'Mission details' : route.taskAssistant ? 'Task assistant' : workspaceSections.find(item => item.tab === route.tab)!.label;
    useEffect(() => { document.title = `${title} · ${workspace.name} · Agentic Company`; }, [title, workspace.name]);
    const open = (path: string) => (event: MouseEvent<HTMLAnchorElement>) => {
        if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
            event.preventDefault();
            navigate(path);
        }
    };
    return <>
    {route.tab !== 'overview' && <header className={detail && !route.taskId ? 'workspace-page-header mission-detail-header' : 'workspace-page-header'}><div><h1 ref={heading} tabIndex={-1}>{title}</h1></div>
        {route.tab === 'missions' && !workspace.archived_at && !isNew && !detail && !route.taskId && store.missions.length > 0 && <ActionButton permission="edit" className="primary-button" onClick={() => go('missions', 'new')}>Start a mission <span>{<Icon name="add"/>}</span></ActionButton>}
      </header>}
    {workspace.archived_at && <p role="status" className="quiet">Archived workspace. Existing work remains available for review.</p>}
    {route.tab !== 'overview' && store.error && <div className="error-banner" role="alert">{store.error}
      <button disabled={!!store.busy} onClick={() => { void store.refresh(); }}>Refresh missions</button></div>}
    {store.pollPaused && <p role="status" className="quiet">Automatic Mission checks are paused. {route.tab==='overview'?<button type="button" onClick={()=>{void store.refresh();}}>Refresh missions</button>:'Use Refresh missions to check again.'}</p>}
    <ChunkBoundary key={route.tab} message="This workspace section could not load. You can open another section or reload this page. Reloading may discard unsaved edits." actionLabel="Reload this page" onFallback={() => window.location.reload()}>
    <Suspense fallback={<p role="status">Loading workspace section…</p>}>
    {route.tab === 'overview' && <WorkspaceDashboard heading={subtitle => <header className="workspace-header">
      <div><p className="workspace-home-kicker">Your workspace</p>
        <h1 ref={heading} tabIndex={-1}>Let’s move work forward.</h1>
        <p>{subtitle}</p></div>
    </header>} workspaceId={workspace.id} blueprintId={workspace.blueprint_id} operatingModel={blueprint?.operating_model ?? 'custom'} identityId={identityId} missions={store.missions} missionLoading={store.loading} missionError={store.error} onRefreshMissions={store.refresh} navigate={navigate} archived={!!workspace.archived_at} assistantDraft={assistantDraft} onAssistantDraftChange={setAssistantDraft}
      assistantProject={assistantProject} onAssistantProjectChange={setAssistantProject} draftFiles={draftFiles} onDraftFilesChange={setDraftFiles}/>}
    {route.tab === 'missions' && <>
      {fromReview && <a href={workspacePath(workspace.id,'reviews')} onClick={open(workspacePath(workspace.id,'reviews'))}
        className="workspace-back-link">← Decisions</a>}
      {(detail || isNew) && !route.taskId && <button className={detail ? 'text-button workspace-back-link mission-detail-back' : 'text-button workspace-back-link'} onClick={() => go('missions')}>← All missions</button>}
      {isNew ? <DirectorPanel workspaceId={workspace.id} defaultPerspective={blueprint?.operating_model ?? 'custom'} objective={objective} onObjectiveChange={setObjective} busy={!!store.busy} onSubmit={async () => {
                    const id = await store.create(objective);
                    if (id) {
                        setObjective('');
                        go('missions', id);
                    }
                }}/> : detail && !store.loading && !selectedMission ? <div className="empty-state"><h3>{store.error ? 'Unable to load mission' : 'Mission unavailable'}</h3><p>{store.error ? 'Refresh before deciding what to do next.' : 'This mission is not in the current workspace. Return to the list or refresh.'}</p>
          <button onClick={() => { void store.refresh(); }}>Refresh missions</button></div> :
                <MissionsPanel workspaceId={workspace.id} store={store} missionId={route.missionId} taskId={route.taskId} navigate={navigate} returnPath={workReturn} onOpen={id => go('missions', id)}/>}
    </>}
    {(route.tab === 'conversations' || route.tab === 'assistant') && <ConversationsPanel key={`${workspace.id}:${route.tab}`} workspaceId={workspace.id}
      startNew={route.newConversation} taskAssistant={route.taskAssistant || route.tab === 'assistant'} initialAgentId={route.newConversationAgentId}
      assistantDesk={route.tab === 'assistant' ? {workspaceName:workspace.name,identityId,archived:!!workspace.archived_at} : undefined}
      initialConversationId={route.conversationId} initialDraft={route.tab === 'assistant' ? assistantDraft : undefined}
      onNewAssistantDraftChange={setAssistantDraft} newAssistantProject={assistantProject} onNewAssistantProjectChange={setAssistantProject}
      newAssistantFiles={draftFiles} onNewAssistantFilesChange={setDraftFiles}
      onOpenConversation={id => navigate(route.tab === 'assistant' ? workspaceAssistantPath(workspace.id, id) : conversationPath(workspace.id, id))}
      onCreated={id => navigate(route.tab === 'assistant' ? workspaceAssistantPath(workspace.id, id) : route.taskAssistant ? taskAssistantPath(workspace.id, id) : conversationPath(workspace.id, id))}
      onOpenTaskAssistant={() => navigate(workspaceAssistantPath(workspace.id))}/>}
    {route.tab === 'knowledge' && <KnowledgePanel key={workspace.id} workspaceId={workspace.id} sourceId={route.sourceId} revision={route.sourceRevision} navigate={navigate}/>}
    {route.tab === 'reviews' && <>
        {!route.improvementId && <nav className="inbox-views" aria-label="Inbox views">
          <a href={workspacePath(workspace.id,'reviews')} onClick={open(workspacePath(workspace.id,'reviews'))}
            aria-current={route.inboxView ? undefined : 'page'}>Decisions</a>
          <a href={inboxAttentionPath(workspace.id)} onClick={open(inboxAttentionPath(workspace.id))}
            aria-current={route.inboxView === 'attention' ? 'page' : undefined}>Work needing attention</a>
        </nav>}
        {route.inboxView === 'attention' ?
          <WorkInbox key={`${identityId}:${workspace.id}:attention`} workspaceId={workspace.id} identityId={identityId}
            refreshKey={taskListVersion} navigate={navigate} position={workPosition} attentionOnly/> :
          <>
            {!route.improvementId && <ReviewInbox key={identityId+':'+workspace.id} workspaceId={workspace.id} navigate={navigate}/>}
            <SkillImprovements key={workspace.id} workspaceId={workspace.id} improvementId={route.improvementId} navigate={navigate}/>
            {!route.improvementId && <ProcessImprovements key={workspace.id} workspaceId={workspace.id}/>}
          </>}
    </>}
    {route.tab === 'tasks' && (route.newTask ? <>
      <a className="text-button workspace-back-link" href={workspacePath(workspace.id, 'tasks')} onClick={open(workspacePath(workspace.id, 'tasks'))}>← All tasks</a>
      <ManualTasks key={workspace.id + 'new'} workspaceId={workspace.id} navigate={navigate} showList={false}
        onCreated={taskId => navigate(manualTaskPath(workspace.id, taskId))}/>
    </> : <div className={`workspace-task-layout${route.taskId ? ' has-task-detail' : ''}`}>
      <WorkInbox key={`${identityId}:${workspace.id}`} workspaceId={workspace.id} identityId={identityId}
        selectedTaskId={route.taskId} refreshKey={taskListVersion} navigate={navigate} position={workPosition}/>
      {route.taskId && <ManualTasks key={workspace.id + route.taskId} workspaceId={workspace.id} taskId={route.taskId}
        navigate={navigate} returnPath={workReturn} onChanged={() => setTaskListVersion(version => version + 1)}/>}
    </div>)}
    {route.tab === 'projects' && <ProjectsPanel key={workspace.id} workspaceId={workspace.id} projectId={route.projectId} missions={store.missions} navigate={navigate}/>}
    {route.tab === 'goals' && <><GoalsPanel key={workspace.id} workspaceId={workspace.id} goalId={route.goalId} navigate={navigate}
      missions={store.missions} onMissionChange={store.remember}/>{!route.goalId&&<RoutinePanel key={workspace.id+':'+identityId} workspaceId={workspace.id} archived={!!workspace.archived_at}/>}</>}
    {route.tab === 'team' && (route.agentId ? <AgentDetail key={`${workspace.id}:${route.agentId}`} workspaceId={workspace.id} agentId={route.agentId} initialView={route.agentView} navigate={navigate}/> : <OrganizationPanel workspaceId={workspace.id} navigate={navigate}/>)}
    {route.tab === 'settings' && <>
      <p className="settings-intro">Configure providers and optional workspace resources. Changes here affect only this workspace.</p>
      <nav className="settings-purpose-links" aria-label="Settings areas"><a href="#model-settings">Models and spending</a> · <a href="#identity-operations">Members, identity and operations</a> · <a href="#tool-connections">Tool connections</a> · <a href="#repository-setup">Repositories</a> · <a href="#version-control">Configuration versions</a> · <a href="#workspace-lifecycle">Workspace</a></nav>
      <div className="workspace-settings-stack">
        <section id="identity-operations" tabIndex={-1}><WorkspaceAdministration key={workspace.id} workspaceId={workspace.id} identityId={identityId}/></section>
        {!workspace.archived_at && <section id="tool-connections" tabIndex={-1}><p>Registered MCP connections support approved catalog discovery; discovery does not authorize tool execution.</p><McpServers key={workspace.id} workspaceId={workspace.id}/></section>}
        <SetupGuide workspaceId={workspace.id}/>
        <ModelConnections key={workspace.id} workspaceId={workspace.id}/>
        <details className="settings-disclosure" id="repository-setup" tabIndex={-1}><summary>Repositories and code sources</summary><SourcesPanel workspaceId={workspace.id}/></details>
        <details className="settings-disclosure" id="version-control" tabIndex={-1}><summary>Native configuration version control</summary><WorkspaceVersionControl key={workspace.id} workspaceId={workspace.id} archived={!!workspace.archived_at}/></details>
        <section id="workspace-lifecycle" tabIndex={-1}><WorkspaceLifecycle key={workspace.id} workspace={workspace} onChange={onWorkspaceChange}/></section>
      </div>
    </>}
    </Suspense>
    </ChunkBoundary>
  </>;
}
