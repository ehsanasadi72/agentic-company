import { useEffect, useRef, useState, type MouseEvent, type ReactNode } from 'react';
import { api, ApiError, type Mission, type OperatingModel, type OrgAgent, type OverviewResources, type ProjectContext, type ReviewInbox, type WorkInboxItem } from './api';
import {addAttachmentFiles, ConversationAttachments, emptyAttachmentDraft, pastedFiles} from './ConversationAttachments';
import { useAccess } from './Access';
import { agentPath, manualTaskPath, newConversationPath, newManualTaskPath, projectPath, taskPath, workspaceAssistantPath, workspacePath } from './routes';
import { overviewActions } from './overviewModel';
import { workItemStatus, workOwnerLabel } from './workBoard';
import OverviewMap from './OverviewMap';
import OverviewSites from './OverviewSites';
import { Icon } from './ui/Icon';
import AssistantProjectContext from './AssistantProjectContext';
import { UiBadge, UiButton, UiPanel, UiSectionState } from './ui/Primitives';
import './WorkspaceDashboard.css';
import './UX1Dashboard.css';
type DashboardData = {
    reviews: ReviewInbox | null;
    tasks: WorkInboxItem[] | null;
    resources: OverviewResources | null;
    errors: string[];
};
export default function WorkspaceDashboard({ heading, workspaceId, blueprintId, operatingModel, identityId, missions, missionLoading, missionError, onRefreshMissions, navigate, archived, assistantDraft, onAssistantDraftChange, assistantProject, onAssistantProjectChange, draftFiles, onDraftFilesChange }: {
    heading: ReactNode;
    workspaceId: string;
    blueprintId: string;
    operatingModel: OperatingModel;
    identityId: string;
    missions: Mission[];
    missionLoading: boolean;
    missionError: string | null;
    onRefreshMissions: () => Promise<void>;
    navigate: (path: string) => void;
    archived: boolean;
    assistantDraft: string;
    onAssistantDraftChange: (text: string) => void;
    assistantProject: ProjectContext | null;
    onAssistantProjectChange: (project: ProjectContext | null) => void;
    draftFiles: typeof emptyAttachmentDraft;
    onDraftFilesChange: (next: typeof emptyAttachmentDraft) => void;
}) {
    const [data, setData] = useState<DashboardData>({ reviews: null, tasks: null, resources: null, errors: [] });
    const [sourceLoading, setSourceLoading] = useState({ reviews: true, tasks: true, resources: true });
    const [sourceFailure, setSourceFailure] = useState<{
        reviews: 'error' | 'forbidden' | null;
        tasks: 'error' | 'forbidden' | null;
        resources: 'error' | 'forbidden' | null;
    }>({ reviews: null, tasks: null, resources: null });
    const [team, setTeam] = useState<OrgAgent[] | null>(null);
    const access = useAccess();
    const generation = useRef(0);
    async function refresh() {
        const ticket = ++generation.current;
        setData(previous => ({ ...previous, errors: [] }));
        setSourceLoading({ reviews: true, tasks: true, resources: true });
        setSourceFailure({ reviews: null, tasks: null, resources: null });
        const current = () => ticket === generation.current;
        const reviews = api.reviews(workspaceId, 0).then(value => { if (current()) {
            setData(previous => ({ ...previous, reviews: value }));
            setSourceFailure(previous => ({ ...previous, reviews: null }));
        } })
            .catch(cause => { if (current()) {
            setData(previous => ({ ...previous, reviews: null, errors: [...previous.errors, 'Reviews unavailable'] }));
            setSourceFailure(previous => ({ ...previous, reviews: cause instanceof ApiError && cause.status === 403 ? 'forbidden' : 'error' }));
        } })
            .finally(() => { if (current())
            setSourceLoading(previous => ({ ...previous, reviews: false })); });
        const tasks = api.workInbox(workspaceId).then(value => { if (current()) {
            setData(previous => ({ ...previous, tasks: value.items }));
            setSourceFailure(previous => ({ ...previous, tasks: null }));
        } })
            .catch(cause => { if (current()) {
            setData(previous => ({ ...previous, tasks: null, errors: [...previous.errors, 'Tasks unavailable'] }));
            setSourceFailure(previous => ({ ...previous, tasks: cause instanceof ApiError && cause.status === 403 ? 'forbidden' : 'error' }));
        } })
            .finally(() => { if (current())
            setSourceLoading(previous => ({ ...previous, tasks: false })); });
        const resources = api.overviewResources(workspaceId).then(value => { if (current()) {
            setData(previous => ({ ...previous, resources: value }));
            setSourceFailure(previous => ({ ...previous, resources: null }));
        } })
            .catch(cause => { if (current()) {
            setData(previous => ({ ...previous, resources: null, errors: [...previous.errors, 'Resource counts unavailable'] }));
            setSourceFailure(previous => ({ ...previous, resources: cause instanceof ApiError && cause.status === 403 ? 'forbidden' : 'error' }));
        } })
            .finally(() => { if (current())
            setSourceLoading(previous => ({ ...previous, resources: false })); });
        await Promise.all([reviews, tasks, resources]);
    }
    useEffect(() => {
        const clear=()=>{generation.current++;setData({reviews:null,tasks:null,resources:null,errors:[]});setTeam(null);};
        const reload=()=>{clear();void refresh();};
        const expire=()=>{clear();setSourceLoading({reviews:false,tasks:false,resources:false});setSourceFailure({reviews:'forbidden',tasks:'forbidden',resources:'forbidden'});};
        void refresh();
        window.addEventListener('agentic_company:permissions-refresh',reload);
        window.addEventListener('agentic_company:session-expired',expire);
        return()=>{generation.current++;window.removeEventListener('agentic_company:permissions-refresh',reload);window.removeEventListener('agentic_company:session-expired',expire);};
    },[workspaceId]);
    const open = (path: string) => (event: MouseEvent<HTMLAnchorElement>) => {
        if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
            event.preventDefault();
            navigate(path);
        }
    };
    const canStartWork = !!access?.edit && !archived;
    const actions = overviewActions(workspaceId, { reviews: sourceLoading.reviews ? null : data.reviews, reviewLoading: sourceLoading.reviews, reviewForbidden: sourceFailure.reviews === 'forbidden',
        missions, missionError: !!missionError, missionLoading, tasks: sourceLoading.tasks ? null : data.tasks, taskLoading: sourceLoading.tasks, taskForbidden: sourceFailure.tasks === 'forbidden',
        resources: sourceLoading.resources ? null : data.resources, agentCount: team?.length, canEdit: canStartWork, canReview: !!access?.review, canManage: !!access?.manage, archived });
    const loading = sourceLoading.reviews || sourceLoading.tasks || sourceLoading.resources;
    const refreshAll = () => { void Promise.all([refresh(), onRefreshMissions()]); };
    const resources = sourceLoading.resources ? null : data.resources;
    const focus = actions.focus;
    const showFocus = !canStartWork || actions.needsYou.length > 0;
    const needsYou = actions.needsYou.filter(item => item.path !== focus.path);
    const visibleWork = !sourceLoading.tasks ? data.tasks?.slice(0, 5) : null;
    const focusProjects = resources?.work_projects?.filter(project =>
        project.workspace_id === workspaceId && project.status === 'active').slice(0, 2) ?? [];
    const taskLink = (task: WorkInboxItem) => task.kind === 'mission' && task.mission_id
        ? taskPath(workspaceId, task.mission_id, task.id) : manualTaskPath(workspaceId, task.id);
    const promptField = useRef<HTMLTextAreaElement>(null);
    const examples = [
        { label: 'Prepare a brief', icon: 'knowledge', prompt: 'Help me prepare a brief for ' },
        { label: 'Plan a project', icon: 'project', prompt: 'Help me plan the work for ' },
        { label: 'Review a result', icon: 'review', prompt: 'Help me review the result of ' },
    ] as const;
    const focusFirst = ['review', 'mission', 'unavailable'].includes(focus.kind);
    const focusCard = showFocus && (
        <section className="overview-focus" aria-label="Next action" data-kind={focus.kind}>
            <Icon name={focus.kind === 'review' ? 'review' : 'activity'} size={18}/>
            <div><h2>{focus.title}</h2><p dir="auto">{focus.description}</p></div>
            <a className="ux-dashboard-primary" href={focus.path} onClick={open(focus.path)}>
                {focus.action}<Icon name="chevronRight" size={15}/>
            </a>
        </section>
    );
    return <section className="workspace-dashboard ux-dashboard" aria-label="Workspace overview">
      {heading}
      <div className="overview-home-grid">
        <div className="overview-console">
          {focusFirst && focusCard}
          {canStartWork && <section className="overview-command" aria-label="Start work">
            <form className="ux-dashboard-composer" onPaste={event => {
                const files = pastedFiles(event.clipboardData);
                if (!files.length) return;
                event.preventDefault();
                onDraftFilesChange(addAttachmentFiles(draftFiles.attachments, files));
            }} onSubmit={event => {
                event.preventDefault();
                navigate(workspaceAssistantPath(workspaceId));
            }}>
              <header>
                <h2>What would you like to get done?</h2>
                <p id="ux-overview-draft-help">Describe the outcome. Refine the request with your Assistant.</p>
              </header>
              <label className="visually-hidden" htmlFor="ux-overview-draft">Ask the Assistant</label>
              <div className="overview-prompt">
                <textarea id="ux-overview-draft" ref={promptField} dir="auto" rows={2} maxLength={5000} value={assistantDraft}
                  onChange={event => onAssistantDraftChange(event.target.value)}
                  placeholder="Prepare a brief, plan a project…" aria-describedby="ux-overview-draft-help"/>
                <UiButton variant="primary" type="submit">
                  {assistantDraft.trim() || draftFiles.attachments.length || assistantProject ? 'Continue in Assistant' : 'Open Assistant'}
                  <Icon name="chevronRight" size={16}/>
                </UiButton>
              </div>
              <div className="overview-prompt-tools">
                <AssistantProjectContext workspaceId={workspaceId} project={assistantProject} onChange={onAssistantProjectChange}/>
                <ConversationAttachments attachments={draftFiles.attachments} notice={draftFiles.notice} disabled={false}
                  onSelect={files => onDraftFilesChange(addAttachmentFiles(draftFiles.attachments, files))}
                  onRemove={id => onDraftFilesChange({attachments: draftFiles.attachments.filter(file => file.requestId !== id), notice: ''})}/>
              </div>
              <div className="overview-prompt-examples" aria-label="Example requests" role="group">
                {examples.map(example => <UiButton key={example.label} onClick={() => {
                    if (!assistantDraft.trim()) onAssistantDraftChange(example.prompt);
                    promptField.current?.focus();
                }}>
                  <Icon name={example.icon} size={14}/>{example.label}
                </UiButton>)}
                <a className="overview-manual-link" href={newManualTaskPath(workspaceId)} onClick={open(newManualTaskPath(workspaceId))}>
                  <Icon name="add" size={14}/> Create a task manually
                </a>
              </div>
            </form>
          </section>}
          {!focusFirst && focusCard}
          {!!focusProjects.length && <section className="overview-projects" aria-labelledby="overview-projects-title">
            <div className="ux-dashboard-section-head">
              <h2 id="overview-projects-title">Work in focus</h2>
              <a href={workspacePath(workspaceId, 'projects')} onClick={open(workspacePath(workspaceId, 'projects'))}>View projects <Icon name="chevronRight" size={14}/></a>
            </div>
            <div className="overview-project-grid">
              {focusProjects.map(project => {
                const path = projectPath(workspaceId, project.id);
                const task = data.tasks?.find(item => project.task_ids.includes(item.id));
                return <a className="overview-project-card" key={project.id} href={path} onClick={open(path)}>
                  <div className="overview-project-card-top"><span><Icon name="project" size={19}/></span><UiBadge>Active project</UiBadge></div>
                  <h3 dir="auto">{project.name}</h3>
                  {task && <p dir="auto">{task.title}</p>}
                  <footer><span>View project work</span><Icon name="chevronRight" size={16}/></footer>
                </a>;
              })}
            </div>
          </section>}
          <section id="workspace-activity" tabIndex={-1} aria-label="Current work">
            <div className="ux-dashboard-section-head">
              <h2>Next on your list</h2>
              {canStartWork && <a href={newManualTaskPath(workspaceId)} onClick={open(newManualTaskPath(workspaceId))}>
                <Icon name="add" size={14}/>New task
              </a>}
              <a href={workspacePath(workspaceId, 'tasks')} onClick={open(workspacePath(workspaceId, 'tasks'))}>All tasks <Icon name="chevronRight" size={14}/></a>
            </div>
            {sourceLoading.tasks ? <UiSectionState state="loading"/> :
              data.tasks === null ? <UiSectionState state={sourceFailure.tasks === 'forbidden' ? 'forbidden' : 'error'}
                onRetry={sourceFailure.tasks === 'forbidden' ? undefined : refresh}/> :
              visibleWork?.length ? <ul className="ux-dashboard-work-list">{visibleWork.map(task => {
                const path = taskLink(task);
                const status = workItemStatus(task);
                return <li key={task.id}><a href={path} onClick={open(path)}>
                  <Icon name="tasks" size={16}/>
                  <span><strong dir="auto">{task.title}</strong>
                    <small>{task.projects?.map(project => <bdi key={project.id}>{project.name} · </bdi>)}<bdi>{workOwnerLabel(task, team ?? [])}</bdi></small>
                  </span>
                  <UiBadge domain="task">{status.label}{status.qaLabel && ' · ' + status.qaLabel}</UiBadge>
                </a></li>;
              })}</ul> : <p className="overview-empty">No tasks to show.</p>}
          </section>
          {canStartWork && <details className="overview-other-starts">
            <summary>Other ways to start</summary>
            <nav className="ux-dashboard-create" aria-label="Other ways to start">
              <a href={workspacePath(workspaceId, 'missions', 'new')} onClick={open(workspacePath(workspaceId, 'missions', 'new'))}><Icon name="mission" size={16}/>Plan a mission</a>
              <a href={newConversationPath(workspaceId)} onClick={open(newConversationPath(workspaceId))}><Icon name="chat" size={16}/>Chat with an agent</a>
            </nav>
          </details>}
          {(data.errors.length > 0 || missionError) && <p className="dashboard-warning" role="alert">
            {Object.values(sourceFailure).includes('forbidden') ? 'Some sections are unavailable for your access.' : 'Some work could not be loaded.'}
          </p>}
          {resources?.sites?.items.length ? <OverviewSites workspaceId={workspaceId} sites={resources.sites} open={open}/> : null}
          <div id="workspace-architecture" tabIndex={-1}>
            <OverviewMap workspaceId={workspaceId} blueprintId={blueprintId} operatingModel={operatingModel} identityId={identityId}
              navigate={navigate} missions={missionLoading ? [] : missions} tasks={sourceLoading.tasks ? null : data.tasks}
              missionLoading={missionLoading} missionError={!!missionError} taskLoading={sourceLoading.tasks}
              resources={resources} resourceLoading={sourceLoading.resources}
              onAgentSummary={agents => setTeam(agents?.filter(agent => agent.workspace_id === workspaceId) ?? null)}/>
          </div>
        </div>
        <aside className="overview-rail" aria-label="Workspace context">
          <section aria-label="Your team">
            <div className="ux-dashboard-section-head"><h2>Your team</h2>
              <a href={workspacePath(workspaceId, 'team')} onClick={open(workspacePath(workspaceId, 'team'))}>Meet the team <Icon name="chevronRight" size={14}/></a></div>
            {team?.length ? <ul className="overview-roster">{team.slice(0, 4).map(agent => {
                const path = agentPath(workspaceId, agent.id);
                return <li key={agent.id}><a href={path} onClick={open(path)}>
                  <span className="overview-agent-avatar" aria-hidden="true">{Array.from(agent.name.trim()).slice(0, 2).join('').toUpperCase()}</span>
                  <span><strong dir="auto">{agent.name}</strong><small dir="auto">{agent.role}</small></span>
                  <Icon name="chevronRight" size={15}/>
                </a></li>;
            })}</ul> : <p className="overview-empty">{team ? 'No agent profiles yet.' : 'Open Team to see agent profiles.'}</p>}
            <a className="overview-architecture-link" href="#workspace-architecture">Architecture <Icon name="chevronRight" size={14}/></a>
          </section>
          {!!visibleWork?.length && <section aria-label="Recent work">
            <div className="ux-dashboard-section-head"><h2>Latest work</h2></div>
            <ul className="overview-latest">{visibleWork.slice(0, 3).map(task => <li key={task.id}>
              <a href={taskLink(task)} onClick={open(taskLink(task))}><strong dir="auto">{task.title}</strong></a>
              <small>{workItemStatus(task).label}</small>
            </li>)}</ul>
          </section>}
          <details className="overview-activity">
            <summary>Needs your attention{needsYou.length ? ' · ' + needsYou.length : ''}</summary>
            <UiPanel className="ux-dashboard-attention" aria-label="Needs your attention">
              <button type="button" onClick={refreshAll} disabled={loading || missionLoading} aria-label="Refresh overview"><Icon name="refresh" size={16}/></button>
              {needsYou.length ? <ul>{needsYou.map(item => <li key={item.path}>
                <a href={item.path} onClick={open(item.path)}>
                  <strong>{item.title}</strong><small dir="auto">{item.description}</small><small>{item.action}</small>
                </a>
              </li>)}</ul> : <p>{loading || missionLoading ? 'Checking work…' : 'No additional items need your attention.'}</p>}
            </UiPanel>
          </details>
        </aside>
      </div>
    </section>;
}
