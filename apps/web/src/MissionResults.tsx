import {lazy, Suspense, useEffect, useState, type MouseEvent} from 'react';
import {api, ApiError, type MissionTask, type OrgAgent, type OrgCollaboration} from './api';
import {useAccess} from './Access';
import {readContextVersion} from './pendingReads';
import {projectMissionResults, recordedResultState} from './missionResults';
import {reviewPath} from './reviewLinks';
import {taskPath} from './routes';
import {Icon} from './ui/Icon';
import {UiBadge, UiButton, UiSectionState} from './ui/Primitives';
import './MissionResults.css';

const SafeMarkdown = lazy(() => import('./ui/SafeMarkdown'));

type Snapshot = {
  scope: string;
  context: number;
  access: NonNullable<ReturnType<typeof useAccess>>;
  tasks: MissionTask[];
  agents: OrgAgent[];
  collaborations: OrgCollaboration[];
  partial: boolean;
};

export default function MissionResults({workspaceId, missionId, planSha, revision, navigate}: {
  workspaceId: string;
  missionId: string;
  planSha: string | null;
  revision: string;
  navigate: (path: string) => void;
}) {
  const access = useAccess();
  const scope = `${workspaceId}:${missionId}:${planSha ?? ''}:${revision}`;
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [readState, setReadState] = useState<'loading' | 'ready' | 'error' | 'forbidden'>('loading');
  const [refresh, setRefresh] = useState(0);
  const [selection, setSelection] = useState<string | null>(null);
  useEffect(() => {
    let current = true;
    const context = readContextVersion();
    setSnapshot(null);
    setReadState('loading');
    if (!access || !planSha) return () => { current = false; };
    void Promise.allSettled([
      api.missionTasks(workspaceId, missionId), api.orgAgents(workspaceId), api.orgCollaborations(workspaceId),
    ]).then(([tasks, agents, collaborations]) => {
      if (!current || context !== readContextVersion()) return;
      if (tasks.status === 'rejected') {
        setReadState(tasks.reason instanceof ApiError && [401, 403].includes(tasks.reason.status) ? 'forbidden' : 'error');
        return;
      }
      // Revocation is never converted into a partial success with retained private evidence.
      const revoked = [agents, collaborations].some(item => item.status === 'rejected'
        && item.reason instanceof ApiError && [401, 403].includes(item.reason.status));
      if (revoked) { setReadState('forbidden'); return; }
      setSnapshot({scope, context, access, tasks: tasks.value,
        agents: agents.status === 'fulfilled' ? agents.value : [],
        collaborations: collaborations.status === 'fulfilled' ? collaborations.value : [],
        partial: agents.status === 'rejected' || collaborations.status === 'rejected'});
      setReadState('ready');
    });
    return () => { current = false; };
  }, [workspaceId, missionId, planSha, scope, access, refresh]);
  useEffect(() => {
    const invalidate = () => { setSnapshot(null); setReadState('loading'); setRefresh(value => value + 1); };
    window.addEventListener('agentic_company:permissions-refresh', invalidate);
    window.addEventListener('agentic_company:session-expired', invalidate);
    return () => {
      window.removeEventListener('agentic_company:permissions-refresh', invalidate);
      window.removeEventListener('agentic_company:session-expired', invalidate);
    };
  }, []);
  const data = access && snapshot?.access === access && snapshot.scope === scope
    && snapshot.context === readContextVersion() ? snapshot : null;
  const projection = projectMissionResults({workspaceId, missionId, planSha,
    tasks: data?.tasks ?? [], collaborations: data?.collaborations ?? []});
  const selected = projection.results.find(item => item.id === selection) ?? projection.results[0];
  const displayed = projection.results.slice(0, 8);
  const go = (path: string) => (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
      event.preventDefault(); navigate(path);
    }
  };
  const headingId = `results-heading-${missionId}`;
  return <section className="mission-results" id={`results-${missionId}`} tabIndex={-1} aria-labelledby={headingId}>
    <header className="mission-results-heading">
      <div><h3 id={headingId}>Results from this mission</h3><p>Inspect recorded advice and work reports before opening the related task.</p></div>
      <UiButton variant="quiet" disabled={readState === 'loading'} onClick={() => setRefresh(value => value + 1)}>
        <Icon name="refresh" size={15}/> Refresh results
      </UiButton>
    </header>
    {!planSha ? <p className="quiet">The current plan revision is unavailable. Refresh the mission to inspect its results.</p>
      : !access ? <p role="status">Results are hidden while workspace access is checked.</p>
      : !data ? <UiSectionState state={readState === 'ready' ? 'loading' : readState} onRetry={() => setRefresh(value => value + 1)}/>
      : <>
        {data.partial && <p className="mission-results-note" role="status">Some team or advice details could not be loaded. Refresh results to try again.</p>}
        {projection.unresolved > 0 && <p className="mission-results-note">Some evidence references are unavailable in the current records. <a href={`#tasks-${missionId}`}>Inspect the related tasks</a>.</p>}
        {!selected ? <div className="mission-results-empty"><Icon name="knowledge"/><div>
          <h4>{projection.unresolved ? 'Recorded results could not be opened' : 'No results recorded for this plan yet'}</h4>
          <p>{projection.unresolved ? 'Refresh results or inspect the referenced evidence in its task.' : 'Advice and work reports appear here when they are recorded.'} <a href={`#tasks-${missionId}`}>View related tasks</a>.</p></div></div>
          : <>
            {projection.results.length > 1 && <div className="mission-result-selector" aria-label="Recorded results">
              {displayed.map(item => <button key={item.id} type="button" aria-pressed={selected.id === item.id}
                onClick={() => setSelection(item.id)}><span>{item.label}</span><strong dir="auto">{item.title}</strong></button>)}
              {projection.results.length > displayed.length && <p>Showing {displayed.length} of {projection.results.length} recorded results. <a href={`#tasks-${missionId}`}>Open tasks for all evidence</a>.</p>}
            </div>}
            <article className="mission-result-preview" aria-label={selected.label + ': ' + selected.title}>
              <header><span className="mission-result-icon"><Icon name={selected.kind === 'advice' ? 'chat' : 'knowledge'}/></span>
                <div><h4 dir="auto">{selected.title}</h4><p>{selected.label} · {selected.kind === 'advice' ? 'Task version' : 'Reported at task version'} {selected.taskVersion}</p></div>
                <UiBadge tone={recordedResultState(selected).tone} domain={selected.kind === 'advice' ? 'review' : 'task'}>{recordedResultState(selected).label}</UiBadge>
              </header>
              <div className="mission-result-body" dir="auto"><Suspense fallback={<p role="status">Opening recorded result…</p>}><SafeMarkdown text={selected.body}/></Suspense></div>
              <footer>
                <div className="mission-result-provenance">
                  {selected.contributorId && <span>Consulted agent · <bdi>{data.agents.find(agent => agent.id === selected.contributorId && agent.workspace_id === workspaceId)?.name ?? 'Profile unavailable'}</bdi></span>}
                  <span>{selected.kind === 'advice' ? 'Advisory evidence' : 'Recorded work report'} · <code title={selected.evidenceHash}>{selected.evidenceHash.slice(0, 12)}</code></span>
                </div>
                <div className="mission-result-actions">
                  {selected.artifact && <a className="ux-button ux-button-secondary" href={`/api/workspaces/${encodeURIComponent(workspaceId)}/artifacts/${encodeURIComponent(selected.artifact.id)}/content`}
                    download={selected.artifact.filename}>Download report</a>}
                  {(() => {
                    const review = selected.kind === 'advice' && selected.state === 'review_ready';
                    const path = review ? reviewPath(workspaceId, {kind: 'task', mission_id: missionId,
                      task_id: selected.taskId, title: selected.title, state: selected.state,
                      task_version: selected.taskVersion, evidence_sha256: selected.evidenceHash})
                      : taskPath(workspaceId, missionId, selected.taskId);
                    return <a className="ux-button ux-button-secondary" href={path} onClick={go(path)}>{review ? 'Inspect task advice' : 'Open related task'} <Icon name="chevronRight" size={15}/></a>;
                  })()}
                </div>
              </footer>
            </article>
          </>}
        {projection.earlierPlanTasks > 0 && <p className="mission-results-note">Results for earlier plans remain available in the task records.</p>}
      </>}
  </section>;
}
