import { useEffect, useRef, useState, type ReactNode } from 'react';
import { ActionButton, ActionForm, useAccess } from './Access';
import { api, type AssistantSettings, type ConversationTurn, type OrgAgent, type Project, type ReviewInbox, type WorkInboxItem } from './api';
import { manualTaskPath, projectPath, taskPath, workspacePath } from './routes';
import { Icon } from './ui/Icon';
import { workCardState } from './workBoard';
import { reviewLabel, reviewPath } from './reviewLinks';

export type AssistantSection = 'work' | 'decisions' | 'settings';
const sections = [['work','Work'], ['decisions','Decisions'], ['settings','Setup']] as const;
type Page<T> = {items:T[];next_cursor:string|null};

export default function AssistantContext({workspaceId, workspaceName, section, onSection, agents, settings,
    settingsError, onRefreshSettings, onSettings, archived, onCompose, composerReady, turns, children}: {
    workspaceId:string;
    workspaceName:string;
    section:AssistantSection;
    onSection:(section:AssistantSection)=>void;
    agents:OrgAgent[];
    settings:AssistantSettings|null;
    settingsError:boolean;
    onRefreshSettings:()=>void;
    onSettings:(settings:AssistantSettings)=>void;
    archived:boolean;
    onCompose:(draft:string)=>void;
    composerReady:boolean;
    turns:ConversationTurn[];
    children?:ReactNode;
}) {
    const [projects,setProjects] = useState<Page<Project>|null>(null);
    const [projectId,setProjectId] = useState('');
    const [projectError,setProjectError] = useState(false);
    const [loadingProjects,setLoadingProjects] = useState(false);
    const [tasks,setTasks] = useState<Page<WorkInboxItem>|null>(null);
    const [taskError,setTaskError] = useState(false);
    const [reviews,setReviews] = useState<ReviewInbox|null>(null);
    const [reviewError,setReviewError] = useState(false);
    const [refresh,setRefresh] = useState(0);
    const projectGeneration = useRef(0);

    async function loadProjects(after?:string) {
        const ticket = ++projectGeneration.current;
        setProjectError(false);
        setLoadingProjects(true);
        try {
            const page = await api.projects(workspaceId,after);
            if (ticket === projectGeneration.current)
                setProjects(old => after && old ? {...page,items:[...old.items,...page.items]} : page);
        } catch {
            if (ticket === projectGeneration.current) setProjectError(true);
        } finally {
            if (ticket === projectGeneration.current) setLoadingProjects(false);
        }
    }

    useEffect(() => {
        void loadProjects();
        return () => {projectGeneration.current++;};
    }, [workspaceId]);
    useEffect(() => {
        let current = true;
        setTasks(null);
        setTaskError(false);
        void api.workInbox(workspaceId,undefined,projectId ? {project_id:projectId} : {}).then(result => {
            if (current) setTasks(result);
        }).catch(() => {if (current) setTaskError(true);});
        return () => {current=false;};
    }, [workspaceId,projectId,refresh]);
    useEffect(() => {
        let current = true;
        setReviews(null);
        setReviewError(false);
        void api.reviews(workspaceId).then(result => {
            if (current) setReviews(result);
        }).catch(() => {if (current) setReviewError(true);});
        return () => {current=false;};
    }, [workspaceId,refresh]);

    const project = projects?.items.find(item => item.id === projectId);
    const pending = tasks?.items.filter(item => workCardState(item.state, item.unfinished_prerequisites).column !== 'outcomes') ?? [];
    const taskLink = (item:WorkInboxItem) => item.mission_id ? taskPath(workspaceId,item.mission_id,item.id) : manualTaskPath(workspaceId,item.id);
    const evidence = turns.filter(turn => turn.run_id || (turn.response_evidence?.length ?? 0) > 0);
    function summarize() {
        if (!project || !tasks) return;
        const rows = tasks.items.slice(0,8).map(item => `- ${item.title} (${workCardState(item.state, item.unfinished_prerequisites).label})`);
        const partial = tasks.next_cursor || tasks.items.length > rows.length;
        onCompose([`Summarize the current tasks for project "${project.name}". Identify what needs attention based on the recorded task states.`,
            partial ? 'This is a partial list of recorded tasks.' : 'Recorded tasks:',
            ...(rows.length ? rows : ['No tasks are listed for this project.'])].join('\n'));
    }

    return <>
      <div className="assistant-panel-heading"><h2>Workspace context</h2><button type="button" aria-label="Refresh workspace context" onClick={() => setRefresh(value=>value+1)}><Icon name="refresh" size={14}/></button></div>
      <div className="assistant-scope"><Icon name="company" size={15}/><span dir="auto">{workspaceName}</span></div>
      <nav className="assistant-context-tabs" aria-label="Context views">{sections.map(([id,label]) =>
        <button type="button" key={id} aria-pressed={section===id} onClick={() => onSection(id)}>{label}{id==='decisions' && !!reviews?.total && <span>{reviews.total}</span>}</button>)}</nav>
      {section==='work' && <>
        <div className="assistant-context-block">
          <label>Filter work by project<select value={projectId} onChange={event=>setProjectId(event.target.value)}>
            <option value="">Entire workspace</option>
            {projects?.items.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label>
          {projects?.next_cursor && <button type="button" disabled={loadingProjects} onClick={() => void loadProjects(projects.next_cursor ?? undefined)}>More projects</button>}
          {projectError && <p role="alert">Could not load projects. <button type="button" onClick={() => void loadProjects()}>Retry</button></p>}
          {project && <div className="assistant-context-actions">
            <a href={projectPath(workspaceId,project.id)}>Open project</a>
            <ActionButton type="button" disabled={!composerReady || !tasks} onClick={summarize}>Draft summary request</ActionButton>
          </div>}
        </div>
        <div className="assistant-context-block">
          <div className="assistant-panel-heading"><h3>Open work</h3><a href={workspacePath(workspaceId,'tasks')}>All tasks</a></div>
          {taskError ? <p role="alert">Could not load tasks for this scope.</p> : !tasks ? <p role="status">Loading tasks…</p> :
            !pending.length ? <p>{tasks.next_cursor ? 'No open tasks in the loaded page.' : 'No open tasks in this scope.'}</p> :
            <ul className="assistant-records">{pending.slice(0,5).map(item => <li key={item.id}>
              <a href={taskLink(item)} dir="auto">{item.title}</a><small>{workCardState(item.state, item.unfinished_prerequisites).label}</small>
            </li>)}</ul>}
        </div>
        {children}
        {!!evidence.length && <div className="assistant-context-block">
          <h3>Evidence and runs</h3>
          <ul className="assistant-records">{evidence.slice(0,4).map(turn => <li key={turn.id}>
            <a href={`#assistant-turn-${turn.id}`}>Open reply details</a>
            <small>{turn.state}{turn.response_evidence?.length ? ` · ${turn.response_evidence.length} reference(s)` : ''}</small>
          </li>)}</ul>
        </div>}
      </>}
      {section==='decisions' && <div className="assistant-context-block">
        <div className="assistant-panel-heading"><h3>Workspace reviews</h3><a href={workspacePath(workspaceId,'reviews')}>Open inbox</a></div>
        {reviewError ? <p role="alert">Could not load reviews.</p> : !reviews ? <p role="status">Loading reviews…</p> :
          !reviews.items.length ? <p>No decisions are recorded in the review inbox.</p> :
          <ul className="assistant-records">{reviews.items.slice(0,6).map((item,index) => <li key={`${item.mission_id}:${item.task_id}:${item.kind}:${index}`}>
            <a href={reviewPath(workspaceId,item)} dir="auto">{item.title}</a>
            <small>{reviewLabel(item.kind)}</small>
          </li>)}</ul>}
      </div>}
      {section==='settings' && <AssistantDefault workspaceId={workspaceId} agents={agents} settings={settings}
        settingsError={settingsError} onRefresh={onRefreshSettings} onSaved={onSettings} archived={archived}/>}
    </>;
}

function AssistantDefault({workspaceId, agents, settings, settingsError, onRefresh, onSaved, archived}: {
    workspaceId:string; agents:OrgAgent[]; settings:AssistantSettings|null; settingsError:boolean;
    onRefresh:()=>void;onSaved:(value:AssistantSettings)=>void;archived:boolean;
}) {
    const access = useAccess();
    const [choice,setChoice] = useState<string|null>(null);
    const [busy,setBusy] = useState(false);
    const [notice,setNotice] = useState('');
    const [error,setError] = useState('');
    const selected = agents.find(item => item.id===settings?.agent_id && item.enabled);
    async function save() {
        if (busy || !settings || choice===null) return;
        setNotice('');
        setError('');
        setBusy(true);
        try {
            const result = await api.updateAssistantSettings(workspaceId,{agent_id:choice || null,expected_version:settings.version});
            onSaved(result);
            setChoice(null);
            setNotice('Default agent saved.');
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : 'Could not change the default agent.');
        } finally {
            setBusy(false);
        }
    }
    return <div className="assistant-context-block">
      <h3>Default agent</h3>
      {settingsError ? <p role="alert">Could not load Assistant settings. <button type="button" onClick={onRefresh}>Retry</button></p> :
        !settings ? <p role="status">Loading settings…</p> : <>
          <p>{selected?.name ?? (settings.agent_id ? 'The saved agent is unavailable.' : 'Assistant routes new requests to a configured workspace agent.')}</p>
          {access?.manage && !archived && <ActionForm permission="manage" className="conversation-form" onSubmit={event=>{event.preventDefault();void save();}}>
            <label>Workspace default agent<select value={choice ?? (selected?.id ?? '')} onChange={event=>setChoice(event.target.value)}>
              <option value="">Automatic routing</option>
              {agents.filter(item=>item.enabled).map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
            </select></label>
            <ActionButton permission="manage" type="submit" disabled={busy || choice===null || (choice || null)===settings.agent_id}>Save default</ActionButton>
          </ActionForm>}
          {notice && <p role="status">{notice}</p>}
          {error && <p role="alert">{error} <button type="button" onClick={()=>{setChoice(null);setError('');onRefresh();}}>Reload</button></p>}
        </>}
      <a href={workspacePath(workspaceId,'team')}>Open team agents</a>
    </div>;
}
