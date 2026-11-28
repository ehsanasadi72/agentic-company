import type { Mission, RepairProgress } from './api';

export const ACTIVE_MISSIONS = new Set(['queued', 'planning', 'execution_queued', 'executing']);
export function missionStatus(mission: Pick<Mission, 'state'> & Partial<Pick<Mission, 'error_code'>>): { label: string; next: string; tone: string } {
  if (mission.error_code === 'PLAN_MODEL_OUTCOME_UNKNOWN') return {
    label: 'Model outcome unknown', tone: 'attention',
    next: 'An administrator must reconcile the model run before you can request another plan.',
  };
  if (['blocked', 'failed'].includes(mission.state) && mission.error_code === 'MODEL_NOT_CONFIGURED') return {
    label: 'Needs model setup', tone: 'attention',
    next: 'Your goal is saved. Ask an administrator to configure the planning model, then request a plan again.',
  };
  const states: Record<Mission['state'], [string, string, string]> = {
    draft: ['Goal saved', 'Request a plan when you are ready. Nothing has been executed.', 'neutral'],
    queued: ['Planning queued', 'Waiting for the planning worker. You can leave this page and return.', 'active'],
    planning: ['Planning', 'The planning worker is preparing a proposal. No code is being changed.', 'active'],
    proposed: ['Plan needs review', 'Read the steps, acceptance criteria and open questions before approving.', 'attention'],
    approved: ['Plan approved', 'Choose Task coordination or a bounded code proposal below. Approval alone does not execute work.', 'neutral'],
    blocked: ['Needs attention', 'Inspect the reason below and resolve the prerequisite before retrying.', 'attention'],
    failed: ['Planning failed', 'Your goal is saved. Inspect the reason and retry only after addressing it.', 'attention'],
    revision_failed: ['Plan revision failed', 'The earlier proposal is preserved. Review the reason and request a new revision explicitly.', 'attention'],
    interrupted: ['Planning interrupted', 'Inspect the interrupted attempt before requesting another plan.', 'attention'],
    execution_queued: ['Change queued', 'Waiting for the worker to apply the explicitly approved change.', 'active'],
    executing: ['Applying approved change', 'The worker is processing the approved artifact. Wait for evidence.', 'active'],
    review_ready: ['Evidence needs review', 'Inspect the exact change and independent QA evidence before deciding.', 'attention'],
    reviewed: ['Evidence reviewed', 'Review has been recorded. This is not a merge or release approval.', 'neutral'],
    changes_required: ['Changes requested', 'Inspect the review feedback and prepare a bounded correction.', 'attention'],
    execution_failed: ['Change failed', 'Inspect execution evidence and the failure reason before another attempt.', 'attention'],
    execution_interrupted: ['Change interrupted', 'Inspect the worktree and execution evidence before retrying.', 'attention'],
  };
  const [label, next, tone] = states[mission.state] ?? ['Unknown status', 'Refresh to retrieve the recorded state.', 'attention'];
  return { label, next, tone };
}

export function repairProgressSummary(progress: RepairProgress) {
  const {next_step: step, qa} = progress;
  const headlines: Record<string, string> = {
    choose_project: 'Which project is this for?',
    plan_review: 'Plan ready for review',
    prepare_tasks: 'Approved tasks need preparation',
    assign_owner: 'Task needs an owner',
    review_owner: 'Task assignment needs review',
    missing_capability: step?.required_capabilities.includes('coding')
      ? 'Repair task needs a coding agent' : 'Task needs a specialist',
    executor_access: 'Your account needs project execution access',
    checkout_needed: 'Project checkout needed',
  };
  const qaLabel = qa?.verdict === 'accepted' ? 'QA accepted'
    : qa?.verdict === 'changes_required' ? 'QA requested changes'
    : qa?.state === 'functional_qa_ready_for_independent_review' || qa?.state === 'functional_qa_failed' ? 'QA awaiting independent review'
    : qa ? 'QA requested' : 'QA not requested';
  const headline = step ? headlines[step.code] ?? 'Work needs attention'
    : qa ? qaLabel : progress.tasks.some(task => task.state === 'active') ? 'Work in progress'
    : progress.tasks.length ? 'Tasks prepared' : 'Repair request saved';
  return {headline, qa: qaLabel, execution: progress.execution_state
    ? 'Execution · ' + progress.execution_state.replaceAll('_', ' ') : 'No execution recorded'};
}

export function repairTaskState(task: RepairProgress['tasks'][number]) {
  const states: Record<string, string> = {
    ready: 'Ready to start', waiting_for_prerequisites: 'Waiting for prerequisites', earlier_plan: 'Earlier plan',
    missing_capability: 'Specialist needed', assign_owner: 'Owner needed', review_owner: 'Assignment needs review',
    active: 'In progress', reviewed: 'Advice reviewed', needs_changes: 'Changes requested',
  };
  const code = task.readiness ?? task.state;
  return states[code] ?? code.replaceAll('_', ' ');
}
