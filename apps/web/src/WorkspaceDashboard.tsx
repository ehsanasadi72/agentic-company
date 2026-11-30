import { useEffect, useRef, useState, type MouseEvent, type ReactNode } from 'react';
import { api, ApiError, type Mission, type OperatingModel, type OrgAgent, type OverviewResources, type ProjectContext, type ReviewInbox, type WorkInboxItem } from './api';
import {addAttachmentFiles, ConversationAttachments, emptyAttachmentDraft, pastedFiles} from './ConversationAttachments';
import { useAccess } from './Access';
import { manualTaskPath, newConversationPath, newManualTaskPath, taskPath, workspaceAssistantPath, workspacePath } from './routes';
import { overviewActions } from './overviewModel';
import { workItemStatus, workOwnerLabel } from './workBoard';
import OverviewMap from './OverviewMap';
import OverviewSites from './OverviewSites';
import { Icon, type IconName } from './ui/Icon';
import AssistantProjectContext from './AssistantProjectContext';
import { UiButton, UiPanel, UiSectionState } from './ui/Primitives';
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
    const metrics: {label: string; value: number | undefined; icon: IconName; tone: string}[] = [
        {label: 'In progress in recent work', value: visibleWork?.filter(task => workItemStatus(task).column === 'progress').length, icon: 'activity', tone: 'progress'},
        {label: 'For review', value: sourceLoading.reviews ? undefined : data.reviews?.total, icon: 'review', tone: 'review'},
        {label: 'Needs attention in recent work', value: visibleWork?.filter(task => workItemStatus(task).column === 'attention').length, icon: 'tasks', tone: 'blocked'},
        resources?.sites?.total ? {label: 'Registered sites', value: resources.sites.total, icon: 'company', tone: 'sites'} :
            {label: 'Agent profiles', value: team?.length, icon: 'agent', tone: 'sites'},
    ];
    return <section className="workspace-dashboard ux-dashboard" aria-label="Workspace overview">
    <div className="overview-console">
      {heading}
      {showFocus && <section className="overview-focus" aria-label="Next action" data-kind={focus.kind}>
          <Icon name="activity" size={19}/>
          {(missionLoading || loading) && focus.kind === 'start' ? <UiSectionState state="loading"/> :
            <><div><p className="overview-next-label">Next action</p><h2>{focus.title}</h2><p className="overview-focus-description" dir="auto">{focus.description}</p></div>
              <a className="ux-dashboard-primary" href={focus.path} onClick={open(focus.path)}>{focus.action}<Icon name="chevronRight"/></a></>}
        </section>}
      <div className="overview-work" data-entry={canStartWork ? 'available' : undefined}>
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
            <label htmlFor="ux-overview-draft"><Icon name="agent" size={19}/> Ask the Assistant</label>
            <textarea id="ux-overview-draft" dir="auto" rows={2} maxLength={5000} value={assistantDraft}
              onChange={event => onAssistantDraftChange(event.target.value)}
              placeholder="Describe what you want to get done…" aria-describedby="ux-overview-draft-help"/>
            <p id="ux-overview-draft-help" className="overview-draft-help">Bring your draft to Assistant and review it before saving.</p>
            <AssistantProjectContext workspaceId={workspaceId} project={assistantProject} onChange={onAssistantProjectChange}/>
            <ConversationAttachments attachments={draftFiles.attachments} notice={draftFiles.notice} disabled={false}
              onSelect={files => onDraftFilesChange(addAttachmentFiles(draftFiles.attachments, files))}
              onRemove={id => onDraftFilesChange({attachments: draftFiles.attachments.filter(file => file.requestId !== id), notice: ''})}/>
            <div className="ux-dashboard-composer-footer">
              <UiButton variant="primary" type="submit">
                {assistantDraft.trim() || draftFiles.attachments.length || assistantProject ? 'Continue in Assistant' : 'Open Assistant'}
                <Icon name="chevronRight" size={16}/>
              </UiButton>
              <a href={newManualTaskPath(workspaceId)} onClick={open(newManualTaskPath(workspaceId))}>
                <Icon name="tasks" size={16}/> Create a task manually
              </a>
            </div>
          </form>
        </section>}
      <div id="workspace-activity" tabIndex={-1}>
      <UiPanel aria-label="Current work"><div className="ux-dashboard-section-head"><h2>Recent work</h2><a href={workspacePath(workspaceId, 'tasks')} onClick={open(workspacePath(workspaceId, 'tasks'))}>All tasks</a></div>
      {sourceLoading.tasks ? <UiSectionState state="loading"/> : data.tasks === null ? <UiSectionState state={sourceFailure.tasks === 'forbidden' ? 'forbidden' : 'error'} onRetry={sourceFailure.tasks === 'forbidden' ? undefined : refresh}/> : visibleWork?.length ? <ul className="ux-dashboard-work-list">{visibleWork.map(task => {
        const path = task.kind === 'mission' && task.mission_id ? taskPath(workspaceId, task.mission_id, task.id) : manualTaskPath(workspaceId, task.id);
        const status = workItemStatus(task);
        return <li key={task.id}><a href={path} onClick={open(path)}><Icon name="tasks"/><span>
          <strong dir="auto">{task.title}</strong>
          <small>{task.projects?.map(project => <bdi key={project.id}>{project.name} · </bdi>)}Owner · <bdi>{workOwnerLabel(task, team ?? [])}</bdi></small>
          <small>{status.label}{status.qaLabel && ' · ' + status.qaLabel}</small>
        </span><Icon name="chevronRight"/></a></li>;
      })}</ul> : <p className="ux-dashboard-clear">No tasks in the loaded list. Start with a conversation or create a task.</p>}</UiPanel>
      </div>
      </div>
      {canStartWork && <details className="overview-other-starts"><summary>Other ways to start</summary><nav className="ux-dashboard-create" aria-label="Other ways to start">
          {([
            { icon: 'mission', label: 'Plan a mission', description: 'Break a goal into related tasks', path: workspacePath(workspaceId, 'missions', 'new') },
            { icon: 'chat', label: 'Chat with an agent', description: 'Choose a specific agent', path: newConversationPath(workspaceId) },
          ] as const).map(item => <a key={item.path} href={item.path} onClick={open(item.path)}>
            <Icon name={item.icon} size={17}/><span><strong>{item.label}</strong><small>{item.description}</small></span><Icon name="chevronRight" size={14}/>
          </a>)}
      </nav></details>}
    <dl className="overview-metrics" aria-label="Workspace activity">
      {metrics.map(metric => <div key={metric.label} data-tone={metric.value ? metric.tone : undefined}>
        <dt><Icon name={metric.icon} size={16}/>{metric.label}</dt>
        <dd>{metric.value ?? <><span aria-hidden="true">—</span><span className="visually-hidden">{loading ? 'Loading' : 'Unavailable'}</span></>}</dd>
      </div>)}
    </dl>
    {(data.errors.length > 0 || missionError) && <p className="dashboard-warning" role="alert">{Object.values(sourceFailure).includes('forbidden') ? 'Some sections are unavailable for your access.' : 'Some activity could not be loaded. Refresh the affected section before relying on its status.'}</p>}
    {resources?.sites?.items.length ? <OverviewSites workspaceId={workspaceId} sites={resources.sites} open={open}/> : null}
      <div id="workspace-architecture" tabIndex={-1}>
    <OverviewMap workspaceId={workspaceId} blueprintId={blueprintId} operatingModel={operatingModel} identityId={identityId} navigate={navigate} missions={missionLoading ? [] : missions} tasks={sourceLoading.tasks ? null : data.tasks} missionLoading={missionLoading} missionError={!!missionError} taskLoading={sourceLoading.tasks} resources={sourceLoading.resources ? null : data.resources} resourceLoading={sourceLoading.resources} onAgentSummary={agents => setTeam(agents?.filter(agent => agent.workspace_id === workspaceId) ?? null)}/>
      </div>
    </div>
    <aside className="overview-rail" aria-label="Workspace activity and resources">
      <details className="overview-activity">
        <summary>
          <Icon name="activity" size={17}/><span>Activity</span>
          {!!needsYou.length && <span className="overview-attention-count" aria-label={`${needsYou.length} items need attention`}>{needsYou.length}</span>}
          <Icon name="chevronRight" className="overview-activity-chevron" size={14}/>
        </summary>
        <div className="overview-activity-content">
      <UiPanel className="ux-dashboard-attention" data-attention={needsYou.length > 0} aria-label="Needs your attention">
        <div className="ux-dashboard-section-head"><h2><Icon name="activity" size={15}/>Needs your attention</h2><button type="button" onClick={refreshAll} disabled={loading || missionLoading} aria-label="Refresh overview"><Icon name="refresh" size={16}/></button></div>
        {(loading || missionLoading) && !needsYou.length ? <UiSectionState state="loading"/> : needsYou.length ? <ul>{needsYou.map((item, index) => <li key={`${item.kind}-${item.path}-${index}`}>
          <a href={item.path} onClick={open(item.path)}><span><strong>{item.description}</strong><small>{item.title}</small></span><span>{item.action} <Icon name="chevronRight"/></span></a>
        </li>)}</ul> : <div className="ux-dashboard-clear ux-dashboard-clear-review"><Icon name="review"/><p>{actions.needsYou.length ? 'No other items need your attention in the loaded work.' : 'No decision waiting for you in the loaded work.'}</p><a href={workspacePath(workspaceId, 'reviews')} onClick={open(workspacePath(workspaceId, 'reviews'))}>Open decisions <Icon name="chevronRight"/></a></div>}

      </UiPanel>
      <UiPanel aria-label="Workspace resources"><h2>Workspace resources</h2>{!sourceLoading.resources && data.resources === null && <UiSectionState state={sourceFailure.resources === 'forbidden' ? 'forbidden' : 'error'} onRetry={sourceFailure.resources === 'forbidden' ? undefined : refresh}/>}
        <dl>{([{ label: 'Conversations', tab: 'conversations', count: data.resources?.my_conversations }, { label: 'Saved sources', tab: 'knowledge', count: data.resources?.visible_knowledge_sources }, { label: 'Standalone tasks', tab: 'tasks', count: data.resources?.standalone_tasks }] as const).map(item => <div key={item.tab}><dt><a href={workspacePath(workspaceId, item.tab)} onClick={open(workspacePath(workspaceId, item.tab))}>{item.label} <Icon name="chevronRight" size={13}/></a></dt><dd>{sourceLoading.resources || !data.resources ? '—' : item.count}</dd></div>)}</dl></UiPanel>
        </div>
      </details>
    </aside>
  </section>;
}
