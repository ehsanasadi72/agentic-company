import {useCallback, useRef, useState} from 'react';
import { api, type AssistantActivity } from './api';
import { workspacePath } from './routes';
import { missionStatus, repairProgressSummary } from './missionStatus';
import { Icon } from './ui/Icon';
import RepairProgressCard from './RepairProgressCard';
import {useAccess} from './Access';
import {useVisibleRead} from './useVisibleRead';
import {UiDialog} from './ui/Primitives';
import './AssistantActivityPanel.css';

const eventTitles: Record<string, string> = {
  message_saved: 'Request saved', workspace_update: 'Workspace update saved', mission_saved: 'Mission saved',
  project_linked: 'Project confirmed', plan_approved: 'Plan approved', tasks_prepared: 'Tasks prepared',
  task_state: 'Task status changed', work_reported: 'Work evidence recorded', execution_requested: 'Execution requested',
  qa_requested: 'QA requested', qa_reviewed: 'QA decision recorded',
};
const runTitles: Record<string, string> = {
  queued: 'Model request queued', dispatching: 'Model request in progress', completed: 'Model run completed',
  unknown: 'Model outcome unknown', cancelled: 'Model request cancelled',
};
const stateLabels: Record<string, string> = {
  approved: 'Plan approved', proposed: 'Awaiting plan approval', draft: 'Draft saved', completed: 'Completed',
  active: 'In progress', review_ready: 'Awaiting review', reviewed: 'Reviewed', accepted: 'Accepted',
  needs_changes: 'Changes requested', changes_required: 'Changes requested', pending: 'Pending',
  local_validation: 'Local test results', patch_candidate: 'Patch candidate', reproduction: 'Reproduction evidence',
};
function stateLabel(value: string) {
  return stateLabels[value] ?? value.replaceAll('_', ' ');
}

function requestStatus(request: AssistantActivity['latest_request']) {
  if (!request) return 'Awaiting a request';
  if (request.state === 'completed') return request.response_available ? 'Response available' : 'Response unavailable';
  if (request.state === 'blocked' && !request.has_run) return 'Awaiting model setup or confirmation';
  if (request.run_state) return runTitles[request.run_state] ?? stateLabel(request.run_state);
  return stateLabel(request.state);
}

export default function AssistantActivityPanel({workspaceId, conversationId, refreshKey, onJump, onRefresh, onSelectRepair, selectedRepairId, latestRepairId}: {
  workspaceId: string; conversationId: string; refreshKey: string;
  onJump: (turnId: string) => boolean; onRefresh: () => void;
  onSelectRepair?: (id: string, title: string, revision: string | null, projectId: string | null) => void;
  selectedRepairId?: string; latestRepairId?: string;
}) {
  const [revision, setRevision] = useState(0);
  const trigger = useRef<HTMLButtonElement>(null);
  const details = useRef<HTMLDialogElement>(null);
  const afterClose = useRef<(() => void) | null>(null);
  const access = useAccess();
  const read = useCallback((signal: AbortSignal) => api.assistantActivity(workspaceId, conversationId, signal),
    [workspaceId, conversationId, access]);
  const {data: activity, loading, error} = useVisibleRead(access ? read : null, `${revision}:${refreshKey}`, shouldPollActivity);
  const repairs = activity?.repairs ?? [];
  const current = repairs.filter(repair => repair.progress);
  const primary = current.find(repair => repair.id === (selectedRepairId ?? latestRepairId)) ?? current[0];
  const others = current.filter(repair => repair.id !== primary?.id);
  const legacy = repairs.filter(repair => !repair.progress);
  const workLabel = primary?.progress ? repairProgressSummary(primary.progress).headline
    : legacy.length ? missionStatus(legacy[0]).label : undefined;
  const activityLabel = activity ? requestStatus(activity.latest_request) : loading ? 'Loading…' : 'Unavailable';
  const visibleLabel = [primary?.progress?.project?.name, workLabel ?? activityLabel].filter(Boolean).join(' · ');

  function closeAndContinue(action: () => void) {
    afterClose.current = action;
    details.current?.close();
  }

  function renderRepair(repair: AssistantActivity['repairs'][number]) {
    return repair.progress && <RepairProgressCard key={repair.id} workspaceId={workspaceId}
      missionId={repair.id} title={repair.title} progress={repair.progress} stale={error}
      selected={selectedRepairId === repair.id}
      onFollowUp={onSelectRepair && !error ? () => closeAndContinue(() => {
        onSelectRepair(repair.id, repair.title, repair.progress?.plan_sha256 ?? null, repair.progress?.project?.id ?? null);
      }) : undefined}
      onChooseProject={() => closeAndContinue(() => {
        if (!onJump(repair.turn_id)) window.location.assign(workspacePath(workspaceId, 'missions', repair.id));
      })}/>;
  }

  return <div className="assistant-status-bar">
    <button ref={trigger} type="button" className="assistant-status-trigger" aria-haspopup="dialog"
      onClick={() => details.current?.showModal()}>
      <Icon name="activity" size={16}/>
      <strong>Activity and work status</strong>
      <span className="truncate" dir="auto" title={visibleLabel}>{error && activity ? 'Last recorded · ' : ''}{visibleLabel}</span>
      <Icon name="chevronRight" size={15}/>
    </button>
    <UiDialog ref={details} returnFocusRef={trigger} className="assistant-status-dialog"
      aria-label="Activity and work status" shouldReturnFocus={() => !afterClose.current}
      onClose={() => {
        const action = afterClose.current;
        afterClose.current = null;
        action?.();
      }}>
    <header className="assistant-status-header">
      <h3>Activity and work status</h3>
      <button type="button" aria-label="Close work status" onClick={() => details.current?.close()}><Icon name="close"/></button>
    </header>
    <p className="assistant-status-model"><strong>Assistant response</strong> · {activityLabel}</p>
    {current.length > 0 && <section className="assistant-work-status" aria-label="Request work status">
      {primary && renderRepair(primary)}
      {others.length > 0 && <details>
        <summary>{activity?.history_limited ? 'Other recent linked missions' : 'Other missions in this conversation'} · {others.length}</summary>
        <div className="assistant-other-missions">{others.map(renderRepair)}</div>
      </details>}
    </section>}
    {error && !activity && <p className="assistant-work-status" role="status">Work status unavailable. Use Refresh activity to check again.</p>}
    <div className="assistant-activity">
    {error && <p role="status">Could not refresh recorded activity.</p>}
    {activity && <div className="assistant-activity-body">
      {legacy.length > 0 && <div className="assistant-activity-repairs" aria-label="Current repair status">
        {legacy.map(repair => <article key={repair.id}>
          <div className="assistant-activity-title">
            <a href={workspacePath(workspaceId, 'missions', repair.id)} dir="auto">{repair.title}</a>
            <span className="assistant-activity-badge">{stateLabel(repair.state)}</span>
          </div>
          <dl>
            <div><dt>Project</dt><dd dir="auto">{repair.project_name ?? 'Waiting for Project'}</dd></div>
            <div><dt>Tasks</dt><dd>{repair.task_count ? `${repair.assigned_count} of ${repair.task_count} assigned` : 'Not prepared'}</dd></div>
            <div><dt>Execution</dt><dd>{repair.execution_state ? stateLabel(repair.execution_state) : 'Not started'}</dd></div>
            <div><dt>Latest QA</dt><dd>{repair.qa_state ? stateLabel(repair.qa_state) : 'Not requested'}</dd></div>
          </dl>
          <p className="assistant-activity-next"><strong>Next step</strong>{' '}
            <span dir="auto">{repair.blockers[0] ?? missionStatus(repair).next}</span></p>
          {repair.blockers.length > 1 && <details className="assistant-activity-blockers">
            <summary>{repair.blockers.length - 1} more {repair.blockers.length === 2 ? 'blocker' : 'blockers'}</summary>
            <ul>{repair.blockers.slice(1).map(blocker => <li key={blocker} dir="auto">{blocker}</li>)}</ul>
          </details>}
          {!repair.project_name && <button type="button" onClick={() => closeAndContinue(() => {
            if (!onJump(repair.turn_id)) window.location.assign(workspacePath(workspaceId, 'missions', repair.id));
          })}>Open repair request</button>}
        </article>)}
      </div>}
      <div className="assistant-activity-history">
        <h3>Recorded events</h3>
        {activity.events.length ? <ol aria-label="Recorded events">{activity.events.map(event => <li key={event.id}>
          <strong>{event.kind === 'model_run' ? runTitles[event.state ?? ''] ?? 'Model status changed'
            : eventTitles[event.kind] ?? 'Activity recorded'}</strong>
          <time dateTime={event.at} title={new Date(event.at).toLocaleString()}>{new Date(event.at).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit', second:'2-digit'})}</time>
          {(event.detail || (event.state && event.kind !== 'model_run')) && <small dir="auto">
            {[event.detail, event.state && event.kind !== 'model_run' ? stateLabel(event.state) : null].filter(Boolean).join(' · ')}
          </small>}
        </li>)}</ol> : <p>No activity recorded yet.</p>}
        {activity.history_limited && <small>Showing recent activity.</small>}
      </div>
    </div>}
    <div className="assistant-activity-tools"><button type="button" disabled={loading} onClick={() => {
      setRevision(value => value + 1);
      onRefresh();
    }}>Refresh activity</button></div>
    </div>
    </UiDialog>
  </div>;
}

function shouldPollActivity(activity: AssistantActivity) {
  const request = activity.latest_request;
  return activity.repairs.some(repair => !['reviewed', 'execution_failed'].includes(repair.state))
    || Boolean(request && ['queued', 'dispatching'].includes(request.run_state ?? request.state));
}
