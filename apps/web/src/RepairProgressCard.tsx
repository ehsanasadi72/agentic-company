import type {RepairProgress} from './api';
import {agentConfigurationPath, projectPath, taskPath, workspacePath} from './routes';
import {taskEvidencePath} from './reviewLinks';
import {repairProgressSummary, repairTaskState} from './missionStatus';
import {persianSpeechLanguage} from './persianSpeechLanguage';
import './RepairProgressCard.css';

export default function RepairProgressCard({workspaceId, missionId, title, progress, missionView, stale, onChooseProject, projectQuestionHref, onFollowUp, selected}: {
  workspaceId: string; missionId: string; title: string; progress: RepairProgress;
  missionView?: boolean; stale?: boolean; onChooseProject?: () => void; projectQuestionHref?: string;
  onFollowUp?: () => void; selected?: boolean;
}) {
  const summary = repairProgressSummary(progress);
  const missionHref = workspacePath(workspaceId, 'missions', missionId);
  const currentTasks = progress.tasks.filter(task => task.readiness !== 'earlier_plan');
  const assigned = currentTasks.filter(task => task.owned).length;
  const qaTask = progress.qa && progress.tasks.find(task => task.id === progress.qa?.task_id);
  const taskId = progress.next_step?.task_id;
  const qaPath = qaTask && taskEvidencePath(workspaceId,missionId,qaTask.id,progress.qa);
  const affectedTask = progress.tasks.find(task => task.id === progress.next_step?.task_id);
  const code = progress.next_step?.code;
  const needsSetup = code === 'checkout_needed' || code === 'executor_access';
  const action = taskId ? {href: taskPath(workspaceId, missionId, taskId), label: 'View task'}
    : code === 'plan_review' ? {href: missionHref + '#plan-' + missionId, label: 'View plan'}
    : needsSetup && progress.project ? {href: projectPath(workspaceId, progress.project.id), label: 'View project'}
    : qaPath ? {href:qaPath, label:'View QA evidence'}
    : progress.execution_state ? {href: missionHref + '#delivery-' + missionId, label: 'View execution evidence'}
    : null;
  const chosenTarget = code === 'choose_project';
  const capabilities = progress.next_step?.required_capabilities;
  const parallel = progress.tasks.find(task => task.readiness !== 'earlier_plan' && task.state === 'active')
    ?? progress.tasks.find(task => task.readiness === 'ready');
  return <article className="repair-progress-card">
    <header>
      <div>
        {missionView ? <p dir="auto">{progress.project?.name ?? 'Project needed'}</p>
          : <><p dir="auto">{progress.project?.name ?? 'Project needed'}</p><a href={missionHref} dir="auto" lang={persianSpeechLanguage(title)}>{title}</a></>}
        <h3>{summary.headline}</h3>
      </div>
      {chosenTarget && onChooseProject ? <button type="button" onClick={onChooseProject}>Open project question</button>
        : chosenTarget && projectQuestionHref ? <a href={projectQuestionHref}>Open project question</a>
        : action && <a href={action.href}>{action.label}</a>}
    </header>
    <div className="repair-progress-facts" role="status">
      {currentTasks.length > 0 && <span>{assigned} of {currentTasks.length} tasks assigned</span>}
      <span>{summary.execution}</span>
      <span>{summary.qa}{progress.qa && <> · <code dir="ltr" title={progress.qa.revision}>{progress.qa.revision.slice(0, 8)}</code></>}</span>
      {progress.work_reported && (progress.work_report_task_id
        ? <a href={taskPath(workspaceId, missionId, progress.work_report_task_id) + '#task-reports-' + progress.work_report_task_id}>View work report</a>
        : <span>Work report received</span>)}
    </div>
    {qaTask && qaPath && action?.href !== qaPath && <p>QA task · <a href={qaPath} dir="auto">{qaTask.title}</a></p>}
    {affectedTask && <p dir="auto">{affectedTask.title}</p>}
    {code === 'review_owner' && affectedTask?.owner_agent_id && <a href={agentConfigurationPath(workspaceId, affectedTask.owner_agent_id)
      + '?' + new URLSearchParams({mission: missionId, task: affectedTask.id}).toString()}>View assigned agent’s setup</a>}
    {!!capabilities?.length && <p>Required capability · {capabilities.map(value => value.replaceAll('_', ' ')).join(', ')}</p>}
    {parallel && parallel.id !== taskId && <p>
      <strong>{repairTaskState(parallel)}</strong>{' · '}
      <a href={taskPath(workspaceId, missionId, parallel.id)} dir="auto">{parallel.title}</a>
      {parallel.owner_name && <> · <bdi>{parallel.owner_name}</bdi></>}
    </p>}
    {chosenTarget && missionView && <p>Confirm the project in the original Assistant conversation.</p>}
    {progress.tasks.length > 0 && <details>
      <summary>Task status</summary>
      <ul>{progress.tasks.map(task => <li key={task.id}>
        <a href={taskPath(workspaceId, missionId, task.id)} dir="auto">{task.title}</a>
        <span dir="auto">{task.owner_name ?? (task.owned ? 'Assigned' : 'Unassigned')}</span>
        <span>{repairTaskState(task)}</span>
      </li>)}</ul>
    </details>}
    {onFollowUp && <div><button type="button" aria-pressed={!!selected} onClick={onFollowUp}>
      {selected ? 'Selected for follow-up' : 'Follow up on this mission'}
    </button></div>}
    {stale && <p role="status">Could not refresh. Showing the last recorded status.</p>}
    <small>Checked <time dateTime={progress.checked_at}>{new Date(progress.checked_at).toLocaleTimeString([], {
      hour: 'numeric', minute: '2-digit',
    })}</time></small>
  </article>;
}
