import type { ReviewItem, TaskQAStatus } from './api';
import { taskPath, workspacePath } from './routes.ts';

const decisions: Record<string, string> = {
  plan: 'Review plan',
  patch: 'Review code proposal',
  execution: 'Review execution evidence',
  task: 'Review task advice',
  functional_qa: 'Review functional QA',
};

export function reviewLabel(kind: string) {
  return Object.hasOwn(decisions, kind) ? decisions[kind] : 'Open review';
}

function qaEvidencePath(path: string, taskId: string, revision?: string | null, job?: string, receipt?: string | null, version?: number) {
  const query = new URLSearchParams({review:'functional_qa'});
  if (revision) query.set('revision', revision);
  if (job) query.set('job', job);
  if (receipt) query.set('receipt', receipt);
  if (version != null) query.set('version', String(version));
  return path + '?' + query + '#task-qa-' + taskId;
}

export function reviewPath(workspaceId: string, item: ReviewItem) {
  const path = item.task_id ? taskPath(workspaceId, item.mission_id, item.task_id)
    : workspacePath(workspaceId, 'missions', item.mission_id);
  if (item.kind === 'functional_qa' && item.task_id) {
    return qaEvidencePath(path, item.task_id, item.evidence_sha256, item.review_id, item.receipt_id, item.qa_version);
  }
  const revision = item.task_version != null ? String(item.task_version) : item.evidence_sha256;
  const query = revision ? '?' + new URLSearchParams({review: item.kind, revision}).toString() : '';
  const section = item.task_id ? 'task-review-' + item.task_id
    : item.kind === 'plan' ? 'plan-' + item.mission_id : 'delivery-' + item.mission_id;
  return path + query + '#' + section;
}

export function taskEvidencePath(workspaceId: string, missionId: string, taskId: string, qa?: TaskQAStatus | null) {
  const path = taskPath(workspaceId, missionId, taskId);
  if (!qa) return path;
  return qaEvidencePath(path, taskId, qa.revision, qa.job_id, qa.receipt_id, qa.version);
}
