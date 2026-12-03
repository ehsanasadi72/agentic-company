import type { MissionTask, OrgAgent, TaskWorkReport } from './api';
import { ownerIssueLabel, taskPlanStatus, waitingForPrerequisites } from './workBoard';

type Step = { label: string; next: string; tone: string };
export const workReportLabels: Record<TaskWorkReport['kind'], string> = {
  reproduction: 'Reproduction evidence recorded',
  patch_candidate: 'Patch candidate recorded',
  local_validation: 'Local tests recorded',
};

const workReportNext: Record<TaskWorkReport['kind'], string> = {
  reproduction: 'Review the reproduction evidence in the Task.',
  patch_candidate: 'Review the candidate and confirm where it can be tested.',
  local_validation: 'Independent QA is pending. Review the local results and verify the candidate on the approved target.',
};

export function taskStatus(task: MissionTask, agents: OrgAgent[]): Step {
  const planState = taskPlanStatus(task.work_readiness);
  if (planState) return {label: planState.label, next: task.work_readiness === 'attempts_exhausted'
    ? 'Review the attempt history before planning more work.' : 'Open the Mission to review its current plan.', tone:'attention'};
  if (task.waiting_for_delegated_child_ids.length > 0) return {
    label: 'Waiting for delegated review', next: 'Open the Child Tasks below. Their evidence must be independently reviewed before the Parent can accept a return.', tone: 'attention',
  };
  if (task.state === 'reviewed') return {
    label: 'Advice reviewed', next: 'Dependent Tasks may use this advisory. This is not code QA, Task completion or release approval.', tone: 'neutral',
  };
  if (task.state === 'pending') {
    if (task.owner_issue) {
      const next = task.owner_issue.code === 'missing_capability'
        ? 'An administrator can configure an enabled agent with the required capabilities.'
        : task.owner_issue.code === 'review_owner' ? 'Review the assigned agent’s capabilities and independence.'
        : 'Assign one of the eligible agents to this task.';
      return {label: ownerIssueLabel(task.owner_issue), next, tone: 'attention'};
    }
    if (task.waiting_for_ids.length > 0 || !!task.dependency_blockers?.length) return {
      label: waitingForPrerequisites, next: 'Open the prerequisite Tasks below and resolve the required evidence first.', tone: 'attention',
    };
    const report = task.work_reports?.[0];
    if (report) return report.artifact ? {
      label: workReportLabels[report.kind], next: workReportNext[report.kind], tone: 'neutral',
    } : {
      label: 'Reported evidence unavailable', next: 'Open the Task to inspect the report and its attachment status.', tone: 'attention',
    };
    if (!task.owner_agent_id) return {
      label: 'Choose an owner', next: 'Assign one accountable Agent profile. Research and advisory work do not require a repository.', tone: 'attention',
    };
    if (!agents.some(agent => agent.id === task.owner_agent_id && agent.enabled)) return {
      label: 'Owner unavailable', next: 'Ask an administrator to inspect the assigned Agent profile in Team. Do not silently replace ownership.', tone: 'attention',
    };
    if (task.readiness === 'ready_to_start') return {
      label: 'Ready for a bounded start', next: 'Start this Task explicitly, or request a bounded specialist consultation. Model and worker availability have not been checked here.', tone: 'neutral',
    };
  }
  if (task.state === 'needs_changes') return task.attempts >= task.attempt_limit ? {
    label: 'Attempt limit reached', next: 'Inspect the review and event history with the operator. No automatic retry is permitted.', tone: 'attention',
  } : {
    label: 'Rework requested', next: 'Read the review feedback, then explicitly start a bounded rework attempt.', tone: 'attention',
  };
  if (task.state === 'review_ready') return {
    label: 'Advice needs review', next: 'Inspect the specialist response and exact evidence below before accepting or requesting changes.', tone: 'attention',
  };
  if (task.state === 'active') {
    if (task.consultation_state === 'waiting') return {
      label: 'Consultation pending', next: 'The request is recorded. Inspect the specialist status below; a queued request is not a completed answer.', tone: 'active',
    };
    if (['blocked', 'invalid'].includes(task.consultation_state ?? '')) return {
      label: 'Consultation needs attention', next: 'Inspect the consultation failure. Resolve the cause before explicitly requesting bounded rework.', tone: 'attention',
    };
    return { label: 'Task started', next: 'Inspect the recorded work or request specialist advice. Starting a Task does not mean an Agent has executed it.', tone: 'active' };
  }
  return { label: 'Status needs inspection', next: 'Refresh the recorded Task state before deciding what to do next.', tone: 'attention' };
}
