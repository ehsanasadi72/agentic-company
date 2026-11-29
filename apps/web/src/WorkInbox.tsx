import { useEffect, useId, useRef, useState, type MouseEvent, type RefObject } from 'react';
import { api, type OrgAgent, type Project, type WorkInboxFilters, type WorkInboxItem } from './api';
import { manualTaskPath, newManualTaskPath, workspacePath } from './routes';
import { taskEvidencePath } from './reviewLinks';
import { ActionButton, useAccess } from './Access';
import './WorkInbox.css';
import { Icon } from './ui/Icon';
import { boardColumns, workItemStatus, workOwnerLabel } from './workBoard';
const inboxFilterCache = new Map<string, WorkInboxFilters>();
type WorkView = 'list' | 'board';
export type WorkPosition = {scope: string; id: string; pages: number; scrollY: number; rowTop: number; listTop: number};
export default function WorkInbox({ workspaceId, identityId, selectedTaskId, refreshKey, navigate, position, attentionOnly = false }: {
    workspaceId: string;
    identityId: string;
    selectedTaskId?: string;
    refreshKey: number;
    navigate: (path: string) => void;
    position?: RefObject<WorkPosition | null>;
    attentionOnly?: boolean;
}) {
    const access = useAccess();
    const cacheKey = identityId + ':' + workspaceId + (attentionOnly ? ':attention' : '');
    const viewKey = 'agentic_company:work-view:' + cacheKey;
    const tagsListId = useId();
    const filterPanelId = useId();
    const [items, setItems] = useState<WorkInboxItem[]>([]);
    const [agents, setAgents] = useState<OrgAgent[]>([]);
    const [projects, setProjects] = useState<Project[]>([]);
    const [projectCursor, setProjectCursor] = useState<string | null>(null);
    const [projectLoading, setProjectLoading] = useState(false);
    const [projectError, setProjectError] = useState('');
    const [knownTags, setKnownTags] = useState<string[]>([]);
    const [cursor, setCursor] = useState<string | null>(null);
    const [draft, setDraft] = useState<WorkInboxFilters>(() => inboxFilterCache.get(cacheKey) ?? {});
    const [filtersOpen, setFiltersOpen] = useState(false);
    const [view, setView] = useState<WorkView>(() => {
        if (attentionOnly) return 'list';
        try { return window.localStorage.getItem(viewKey) === 'board' ? 'board' : 'list'; }
        catch { return 'list'; }
    });
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const generation = useRef(0);
    const projectGeneration = useRef(0);
    const tagsGeneration = useRef(0);
    const previousRefreshKey = useRef(refreshKey);
    const filters = useRef<WorkInboxFilters>(attentionOnly ? {attention: 'true'} : inboxFilterCache.get(cacheKey) ?? {});
    const loadedPages = useRef(0);
    const inbox = useRef<HTMLElement>(null);
    const [returning, setReturning] = useState(() => position?.current?.scope === cacheKey);
    async function load(after?: string, pages = 1) {
        const ticket = ++generation.current;
        setLoading(true);
        setError('');
        try {
            const applied = filters.current;
            let page = await api.workInbox(workspaceId, after, applied);
            const loaded = [...page.items];
            let count = 1;
            while (count < pages && page.next_cursor && ticket === generation.current) {
                page = await api.workInbox(workspaceId, page.next_cursor, applied);
                loaded.push(...page.items);
                count++;
            }
            if (ticket !== generation.current)
                return;
            setItems(previous => Array.from(new Map((after ? [...previous, ...loaded] : loaded).map(item => [item.id, item])).values()));
            setCursor(page.next_cursor);
            loadedPages.current = after ? loadedPages.current + count : count;
        }
        catch (cause) {
            if (ticket === generation.current)
                setError(cause instanceof Error ? cause.message : 'Unable to load work.');
        }
        finally {
            if (ticket === generation.current)
                setLoading(false);
        }
    }
    async function loadProjects(after?: string) {
        const ticket = ++projectGeneration.current;
        setProjectLoading(true);
        setProjectError('');
        try {
            const page = await api.projects(workspaceId, after);
            if (ticket !== projectGeneration.current) return;
            setProjects(previous => after ? [...previous, ...page.items.filter(item => !previous.some(old => old.id === item.id))] : page.items);
            setProjectCursor(page.next_cursor);
        } catch {
            if (ticket === projectGeneration.current) setProjectError('Project choices could not be loaded.');
        } finally {
            if (ticket === projectGeneration.current) setProjectLoading(false);
        }
    }
    async function loadTags() {
        const ticket = ++tagsGeneration.current;
        try {
            const result = await api.workTags(workspaceId);
            if (ticket === tagsGeneration.current) setKnownTags(result.items);
        } catch {
            if (ticket === tagsGeneration.current) setKnownTags([]);
        }
    }
    useEffect(() => {
        setItems([]);
        setCursor(null);
        void load(undefined, position?.current?.scope === cacheKey ? position.current.pages : 1);
        if (!attentionOnly) {
            void loadProjects();
            void loadTags();
        }
        let active = true;
        void api.orgAgents(workspaceId).then(rows => { if (active)
            setAgents(rows); }).catch(() => { if (active)
            setAgents([]); });
        return () => { active = false; generation.current++; projectGeneration.current++; tagsGeneration.current++; };
    }, [workspaceId, attentionOnly]);
    useEffect(() => {
        if (refreshKey !== previousRefreshKey.current) {
            previousRefreshKey.current = refreshKey;
            void load(undefined, loadedPages.current || 1);
            if (!attentionOnly) void loadTags();
        }
    }, [refreshKey]);
    useEffect(() => {
        const saved = position?.current;
        if (!position || !saved || saved.scope !== cacheKey || selectedTaskId || loading || error || !returning) return;
        const frame = window.requestAnimationFrame(() => {
            const row = inbox.current?.querySelector<HTMLAnchorElement>(`[data-task-id="${CSS.escape(saved.id)}"]`);
            const list = row?.closest('.work-inbox-list');
            if (list) list.scrollTop = saved.listTop;
            if (row) {
                row.focus({preventScroll: true});
                window.scrollBy(0, row.getBoundingClientRect().top - saved.rowTop);
            } else {
                window.scrollTo(0, saved.scrollY);
            }
            position.current = null;
            setReturning(false);
        });
        return () => window.cancelAnimationFrame(frame);
    }, [cacheKey, selectedTaskId, loading, error, position, returning]);
    function apply(next: WorkInboxFilters) {
        if (position) position.current = null;
        setReturning(false);
        filters.current = next;
        inboxFilterCache.set(cacheKey, next);
        setItems([]);
        setCursor(null);
        void load();
    }
    function chooseView(next: WorkView) {
        setView(next);
        try { window.localStorage.setItem(viewKey, next); } catch { /* The view still applies to the open page. */ }
    }
    const open = (path: string) => (event: MouseEvent<HTMLAnchorElement>) => {
        if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        navigate(path);
    };
    const mine = filters.current.owner === 'mine';
    const attention = filters.current.attention === 'true';
    const filterCount = [filters.current.kind, !mine && filters.current.owner, filters.current.project_id, filters.current.tag].filter(Boolean).length;
    const filtered = Boolean(filterCount || mine || attention || filters.current.q);
    const [readingCue,setReadingCue] = useState('');
    const [readError,setReadError] = useState('');

    async function markRead(item:WorkInboxItem) {
        if(!item.attention || readingCue)return;
        setReadingCue(item.id);
        setReadError('');
        try {
            const receipt=await api.markTaskAttentionRead(workspaceId,item.id,item.attention.cue);
            setItems(current=>current.map(row=>row.id===item.id && row.attention?.cue===receipt.cue
              ? {...row,attention:receipt} : row));
        } catch(cause) {
            setReadError(cause instanceof Error ? cause.message : 'Could not mark task as read.');
        } finally {
            setReadingCue('');
        }
    }

    function workCard(item: WorkInboxItem) {
        const path = item.kind === 'mission' && item.mission_id ? taskEvidencePath(workspaceId, item.mission_id, item.id, item.functional_qa) : manualTaskPath(workspaceId, item.id);
        const ownerLabel = workOwnerLabel(item, agents.filter(agent => agent.workspace_id === workspaceId));
        const status = workItemStatus(item);
        return <li key={item.id}><a className="work-inbox-row" href={path}
          data-task-id={item.id} aria-current={item.id === selectedTaskId ? 'page' : undefined} onClick={event => {
            if (position && !event.button && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
                const row = event.currentTarget;
                position.current = {scope:cacheKey, id:item.id, pages:loadedPages.current, scrollY:window.scrollY,
                    rowTop:row.getBoundingClientRect().top, listTop:row.closest('.work-inbox-list')?.scrollTop ?? 0};
                setReturning(true);
            }
            open(path)(event);
          }}>
          <div className="work-inbox-summary"><strong dir="auto">{item.title}</strong>
            {item.expected_result?.trim() && <p className="work-inbox-result" dir="auto">{item.expected_result}</p>}
            {(item.kind === 'mission' || item.priority !== 'normal' || item.due_on) && <small>
              {[item.kind === 'mission' && 'Mission', item.priority !== 'normal' && `${item.priority} priority`, item.due_on && `Due ${item.due_on}`].filter(Boolean).join(' · ')}
            </small>}
            {!!item.projects?.length && <small className="work-inbox-projects">
              {item.projects.slice(0, 2).map(project => <bdi key={project.id}>{project.name}</bdi>)}
              {item.projects.length > 2 && <span>+{item.projects.length - 2} projects</span>}
            </small>}
            {!!item.tags?.length && <span className="work-inbox-tags">{item.tags.map(tag => <span key={tag} dir="auto">{tag}</span>)}</span>}
          </div>
          <span className="work-inbox-owner" dir="auto"><Icon name="team" size={14}/>{ownerLabel}</span>
          <span className="work-inbox-state" data-state={item.state} data-column={status.column}>{status.label}{status.qaLabel && <small>{status.qaLabel}</small>}</span>
          <Icon name="chevronRight"/>
        </a>{item.attention&&<div className="work-inbox-attention-receipt">
          {item.attention.read ? <small>Read</small> : <button type="button" disabled={!!readingCue}
            aria-label={`Mark ${item.title} as read`} onClick={()=>void markRead(item)}>Mark as read</button>}
        </div>}</li>;
    }
    return <section ref={inbox} className="work-inbox" aria-label="Workspace work inbox">
    {readError&&attention&&<p role="alert">{readError}</p>}
    <div className="section-heading"><div className="work-inbox-heading"><h2>{attentionOnly ? 'Work needing attention' : 'Work queue'}</h2>
      {!attentionOnly && <div className="work-view-switch" role="group" aria-label="Task view">
      <button type="button" aria-pressed={view === 'list'} onClick={() => chooseView('list')}>List</button>
      <button type="button" aria-pressed={view === 'board'} onClick={() => chooseView('board')}>Board</button>
      </div>}</div>
      <div className="work-inbox-toolbar"><button type="button" disabled={loading} onClick={() => void load()}>Refresh</button>
        {!attentionOnly && <ActionButton permission="edit" type="button" className="work-inbox-new" onClick={() => navigate(newManualTaskPath(workspaceId))}><Icon name="add"/> New task</ActionButton>}</div></div>
    {!attentionOnly && <form className="work-inbox-filters" onSubmit={event => {
      event.preventDefault();
      apply({...draft, tag:draft.tag?.trim() || undefined, q:draft.q?.trim() || undefined});
      setFiltersOpen(false);
    }}>
      <label>Search tasks <input dir="auto" type="search" value={draft.q ?? ''} maxLength={120} onChange={event => setDraft({...draft, q:event.target.value})}/></label>
      <button type="button" className="work-inbox-my-tasks" aria-pressed={mine} onClick={() => {
        const owner = mine ? undefined : 'mine';
        setDraft(current => ({...current, owner}));
        apply({...filters.current, owner});
      }}>My tasks</button>
      <button type="button" className="work-inbox-attention" aria-pressed={attention} onClick={() => {
        const value = attention ? undefined : 'true';
        setDraft(current => ({...current, attention:value}));
        apply({...filters.current, attention:value});
      }}>Needs attention</button>
      <button className="work-inbox-filter-toggle" type="button" aria-expanded={filtersOpen}
        aria-controls={filterPanelId} onClick={() => setFiltersOpen(current => !current)}>
        Filters{filterCount ? ` (${filterCount})` : ''}
      </button>
      <div id={filterPanelId} className="work-inbox-filter-options" data-expanded={filtersOpen}>
      <label>Task type <select value={draft.kind ?? ''} onChange={event => setDraft({...draft, kind:event.target.value as WorkInboxFilters['kind']})}><option value="">All tasks</option><option value="mission">Mission tasks</option><option value="standalone">Standalone tasks</option></select></label>
      <label>Owner <select value={draft.owner ?? ''} onChange={event => setDraft({...draft, owner:event.target.value as WorkInboxFilters['owner']})}><option value="">All owners</option><option value="mine">My tasks</option><option value="agent">Agent tasks</option><option value="unassigned">Unassigned</option></select></label>
      <label>Project <select value={draft.project_id ?? ''} onChange={event => setDraft({...draft, project_id:event.target.value})}><option value="">All projects</option>
        {draft.project_id && !projects.some(project => project.id === draft.project_id) && <option value={draft.project_id}>Selected project</option>}
        {projects.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
      </select></label>
      {projectCursor && <button type="button" disabled={projectLoading} onClick={() => void loadProjects(projectCursor)}>More projects</button>}
      {projectError && <button type="button" onClick={() => void loadProjects()}>Retry projects</button>}
      <label>Tag <input dir="auto" value={draft.tag ?? ''} maxLength={40} list={tagsListId} onChange={event => setDraft({...draft, tag:event.target.value})}/></label>
      <datalist id={tagsListId}>{knownTags.map(label => <option key={label} value={label}/>)}</datalist>
      </div>
      <button type="submit" disabled={loading}>Apply</button>
      {filtered && <button type="button" onClick={() => {setDraft({}); apply({});}}>Clear filters</button>}
    </form>}
    {error && <p role="alert">Work inbox could not be refreshed: {error}. <button type="button" onClick={() =>
      void load(undefined, returning && position?.current?.scope === cacheKey ? position.current.pages : 1)}>Retry</button></p>}
    {loading && <p role="status">Loading workspace work…</p>}
    {!loading && !error && !items.length && !cursor && <div className="work-inbox-empty"><span className="work-inbox-empty-icon" aria-hidden="true"><Icon name="tasks"/></span><h3>{attentionOnly ? 'No work needs attention' : filtered ? 'No matching tasks' : 'No tasks yet'}</h3>
      <p>{attentionOnly ? 'Blocked tasks and work that needs a decision appear here.' : filtered ? 'Change or clear the filters to see more work.' : access?.edit ? 'Create a task with an owner and expected result, or start a mission when several tasks need to move together.' : 'Tasks will appear here when an editor creates work.'}</p>
      {!filtered && access?.edit && <div className="work-inbox-empty-actions"><ActionButton permission="edit" type="button" className="work-inbox-new" onClick={() => navigate(newManualTaskPath(workspaceId))}>Create a task</ActionButton><a href={workspacePath(workspaceId, 'missions', 'new')} onClick={open(workspacePath(workspaceId, 'missions', 'new'))}>Start a mission →</a></div>}
    </div>}
    {!loading && !error && !items.length && cursor && <p role="status">No matches in the tasks checked so far.</p>}
    {!!items.length && <p className="work-inbox-loaded" role="status">{items.length} {items.length === 1 ? 'task' : 'tasks'}{cursor || view === 'board' ? ' loaded' : ''}</p>}
    {!!items.length && (view === 'list' ?
      <div className="work-inbox-table">
        <div className="work-inbox-columns" aria-hidden="true"><span>Task</span><span>Owner</span><span>Status</span></div>
        <ul className="work-inbox-list" aria-busy={loading}>{items.map(workCard)}</ul>
      </div> :
      <div className="work-board" aria-label="Task board" role="region" aria-busy={loading}>{boardColumns.map(([key, label]) => {
        const cards = items.filter(item => workItemStatus(item).column === key);
        return <section className="work-board-column" key={key} aria-label={label}>
          <h3>{label} <span>{cards.length}</span></h3>
          {cards.length ? <ul className="work-inbox-list">{cards.map(workCard)}</ul> : <p>No loaded tasks</p>}
        </section>;
      })}</div>)}
    {!error && cursor && <button type="button" disabled={loading} onClick={() => void load(cursor)}>Load more work</button>}
  </section>;
}
