import type {MissionTask, OrgCollaboration, TaskWorkReport} from './api';

export type RecordedMissionResult = {
  id: string;
  taskId: string;
  title: string;
  kind: 'advice' | TaskWorkReport['kind'];
  label: string;
  body: string;
  taskVersion: number;
  evidenceHash: string;
  artifact: TaskWorkReport['artifact'];
  currentOwnerId: string | null;
  contributorId: string | null;
  state: MissionTask['state'];
  recordedAt: string | null;
};

const reportLabels: Record<TaskWorkReport['kind'], string> = {
  reproduction: 'Reproduction evidence',
  patch_candidate: 'Patch candidate',
  local_validation: 'Local validation report',
};

/** Read-only projection of recorded evidence; never manufactures a deliverable or review. */
export function projectMissionResults({workspaceId, missionId, planSha, tasks, collaborations}: {
  workspaceId: string;
  missionId: string;
  planSha: string | null;
  tasks: readonly MissionTask[];
  collaborations: readonly OrgCollaboration[];
}) {
  const results: RecordedMissionResult[] = [];
  let unresolved = 0;
  let earlierPlanTasks = 0;
  if (!planSha) return {results, unresolved, earlierPlanTasks};
  const seen = new Set<string>();
  for (const task of tasks) {
    if (task.workspace_id !== workspaceId || task.mission_id !== missionId) continue;
    if (task.plan_sha256 !== planSha) { earlierPlanTasks++; continue; }
    if (seen.has(task.id)) continue;
    seen.add(task.id);
    if (task.evidence_kind === 'consultation' && task.evidence_ref_id) {
      const advice = collaborations.find(item => item.id === task.evidence_ref_id
        && item.mission_id === missionId && item.from_agent_id === task.owner_agent_id);
      if (advice?.response?.trim() && task.evidence_sha256 && task.version > 0) {
        results.push({
          id: `${task.id}:advice:${advice.id}`, taskId: task.id, title: task.title,
          kind: 'advice', label: 'Recorded advice', body: advice.response,
          taskVersion: task.version, evidenceHash: task.evidence_sha256, artifact: null,
          currentOwnerId: task.owner_agent_id, contributorId: advice.to_agent_id,
          state: task.state, recordedAt: null,
        });
      } else unresolved++;
    }
    const reports = new Set<string>();
    for (const report of task.work_reports ?? []) {
      if (reports.has(report.id)) continue;
      reports.add(report.id);
      if (!Object.hasOwn(reportLabels, report.kind) || !report.summary?.trim()
          || !report.artifact_sha256 || report.task_version < 1 || report.task_version > task.version) {
        unresolved++;
        continue;
      }
      results.push({
        id: `${task.id}:report:${report.id}`, taskId: task.id, title: task.title,
        kind: report.kind, label: reportLabels[report.kind], body: report.summary,
        taskVersion: report.task_version, evidenceHash: report.artifact_sha256,
        artifact: report.artifact, currentOwnerId: task.owner_agent_id, contributorId: null,
        state: task.state, recordedAt: report.created_at,
      });
    }
  }
  const time = (value: string | null) => value && Number.isFinite(Date.parse(value)) ? Date.parse(value) : 0;
  results.sort((a, b) => {
    const awaiting = (item: RecordedMissionResult) => Number(item.kind === 'advice' && item.state === 'review_ready');
    return awaiting(b) - awaiting(a) || time(b.recordedAt) - time(a.recordedAt) || a.id.localeCompare(b.id);
  });
  return {results, unresolved, earlierPlanTasks};
}

export function recordedResultState(result: RecordedMissionResult) {
  if (result.kind !== 'advice') return {label: 'Report recorded', tone: 'neutral' as const};
  if (result.state === 'review_ready') return {label: 'Advice needs review', tone: 'warning' as const};
  if (result.state === 'needs_changes') return {label: 'Changes requested', tone: 'warning' as const};
  if (result.state === 'reviewed') return {label: 'Advice reviewed', tone: 'neutral' as const};
  return {label: 'Advice recorded', tone: 'neutral' as const};
}
