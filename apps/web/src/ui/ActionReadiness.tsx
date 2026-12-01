import {useActionReadiness} from '../useActionReadiness';
import type {ActionReadinessAction, ActionReadinessScope} from '../api';
import './ActionReadiness.css';

const EMPTY_SCOPE: ActionReadinessScope = {};
const MESSAGES: Record<string, string> = {
  ACTION_NOT_ALLOWED: 'Your workspace role does not allow this action.',
  WORKSPACE_INACTIVE: 'This workspace is archived.',
  REQUEST_SCOPE_REQUIRED: 'Choose the conversation, mission or task for this action.',
  AGENT_REQUIRED: 'Choose an enabled Agent before continuing.',
  AGENT_UNAVAILABLE: 'The selected Agent is unavailable.',
  MODEL_SETUP_REQUIRED: 'Model setup needs attention.',
  CAPACITY_NOT_CONFIGURED: 'Model capacity is not configured.',
  PRICE_NOT_CONFIGURED: 'Model pricing is not configured.',
  BUDGET_NOT_CONFIGURED: 'A workspace budget is not configured.',
  BUDGET_EXCEEDED: 'The available workspace budget is insufficient.',
  PROJECT_EXECUTION_UNAVAILABLE: 'Project execution is unavailable for this scope.',
  PLAN_REVIEW_REQUIRED: 'Review and approve the current plan first.',
  TASK_DEPENDENCIES_PENDING: 'Required task dependencies are not complete.',
  ATTEMPTS_EXHAUSTED: 'The allowed attempts have been used.',
  OUTCOME_UNKNOWN: 'The previous execution outcome needs reconciliation.',
  EXACT_PREFLIGHT_REQUIRED: 'The exact action preflight is required before continuing.',
  CAPABILITY_NOT_IMPLEMENTED: 'This action is not currently supported.',
};

const PREFLIGHT_NEXT_STEPS: Record<string, string> = {
  conversation: 'Open the saved conversation and refresh its reply preflight.',
  mission_plan: 'Open the mission and review its current plan.',
  task_consultation: 'Open the task and review its consultation preflight.',
  document_review: 'Open the delivery review and confirm the exact revision.',
  task_dispatch: 'Open the task and review its dispatch preflight.',
  task_development: 'Open the task and review its development preflight.',
  task_functional_qa: 'Open the task and review its functional-QA preflight.',
};

function remediationMessage(check: ActionReadinessView['checks'][number]): string | null {
  const remediation = check.remediation;
  if (!remediation) return null;
  switch (remediation.kind) {
    case 'ask_admin':
      return 'Ask a workspace administrator to resolve this prerequisite, then refresh readiness.';
    case 'select_agent':
      return 'Choose an enabled Agent for this scope, then refresh readiness.';
    case 'open_route':
      return PREFLIGHT_NEXT_STEPS[remediation.route_key ?? '']
        ?? 'Open the related workspace item and refresh its exact preflight.';
  }
}

export default function ActionReadiness({workspaceId, action, scope = EMPTY_SCOPE, title = 'Action readiness'}: {
  workspaceId: string; action: ActionReadinessAction; scope?: ActionReadinessScope; title?: string;
}) {
  const {data, error, loading, stale, refresh} = useActionReadiness(workspaceId, action, scope);
  if (!data) return <section className="action-readiness" aria-live="polite" aria-label={title}>
    <p role={error ? 'alert' : 'status'}>{(error ? 'Readiness could not be checked. Refresh or ask a workspace administrator.' : stale ? 'This readiness snapshot expired. Refresh before relying on it.' :
      loading ? 'Checking current action readiness…' : 'Action readiness is unavailable.')}</p>
    <button type="button" onClick={refresh} disabled={loading}>Refresh readiness</button>
  </section>;
  const ready = data.supported && data.authorization === 'allowed' && data.readiness === 'ready';
  const outstanding = data.checks.filter(check => check.status !== 'passed');
  const message = !data.supported ? 'This action is not currently supported.' :
    data.authorization === 'denied' ? 'Your workspace role does not allow this action.' :
    data.authorization === 'unknown' ? 'Permission for this action could not be confirmed.' :
    ready ? 'Current prerequisites are satisfied.' :
    outstanding.length ? MESSAGES[outstanding[0].code] ?? 'A required prerequisite could not be confirmed.' :
    'Action readiness could not be confirmed.';
  return <section className="action-readiness" data-state={ready ? 'ready' : data.readiness} aria-live="polite" aria-label={title}>
    <div><strong>{ready ? 'Ready to continue' : data.readiness === 'unknown' ? 'Readiness unknown' : 'Action blocked'}</strong>
      <p>{message}</p></div>
    {!ready && outstanding.length > 1 && <ul>{outstanding.slice(1, 4).map(check => <li key={check.code}>{MESSAGES[check.code] ?? 'A prerequisite needs attention.'}</li>)}</ul>}
    {outstanding[0] && remediationMessage(outstanding[0]) && <p className="action-readiness-next"><strong>Next step:</strong> {remediationMessage(outstanding[0])}</p>}
    <p className="action-readiness-note">This is a short-lived status snapshot, not an execution token. The server rechecks permission and prerequisites when an action starts.</p>
    <button type="button" onClick={refresh}>Refresh readiness</button>
  </section>;
}
