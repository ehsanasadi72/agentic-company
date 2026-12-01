import type { WorkInboxSummary } from '../api';
import { boardColumns } from '../workBoard';
import { workSummaryAgentActivity, workSummaryScopeLabel } from '../workInboxPresentation';
import './WorkSummary.css';

export function WorkSummaryBody({summary}: {summary: WorkInboxSummary}) {
    return <div className="work-summary-body">
        <div className="work-summary-counts">
            {boardColumns.map(([key, label]) => <div key={key}>
                <span>{label}</span><strong>{summary.board_counts[key]}</strong>
            </div>)}
        </div>
        <div className="work-summary-notes">
            <p>{summary.waiting_decisions} waiting for review · {summary.blocked_work} blocked · {summary.unverified_reports} unverified reports</p>
            <p>{summary.recorded_outcomes.advice_reviewed} advice reviews recorded · {summary.recorded_outcomes.manual_completion_reported} human completion reports (not verified)</p>
            <p>{workSummaryAgentActivity(summary)}</p>
            {summary.model_runs.available && <small>Run counts include only conversations owned by your current identity.</small>}
        </div>
    </div>;
}

export function AgentWorkSummary({summary, agentId, loading = false}: {
    summary: WorkInboxSummary | null;
    agentId: string;
    loading?: boolean;
}) {
    if (loading) return <p className="work-summary-state">Checking assigned work…</p>;
    if (!summary) return <p className="work-summary-state">Assigned work activity is unavailable.</p>;
    const profile = summary.assigned_agent_profiles.find(item => item.agent_id === agentId);
    if (!profile) return <p className="work-summary-state">
        {summary.complete
            ? 'No Agent-owned tasks in this view.'
            : `No Agent-owned tasks found in the first ${summary.scanned_count} checked tasks; more may exist.`}
    </p>;
    const runs = profile.model_run_counts;
    return <div className="work-summary-agent-activity">
        <p><strong>{profile.task_count} assigned {profile.task_count === 1 ? 'task' : 'tasks'}</strong> in this view</p>
        <p>{profile.board_counts.todo} to do · {profile.board_counts.progress} in progress · {profile.board_counts.review} in review · {profile.board_counts.attention} needing attention · {profile.board_counts.outcomes} recorded outcomes</p>
        <p>{summary.model_runs.available
            ? `Your conversation runs: ${runs.queued} queued · ${runs.dispatching} dispatching · ${runs.unknown} unknown · ${runs.completed} completed · ${runs.cancelled} cancelled`
            : 'Private run activity is unavailable for this identity.'}</p>
    </div>;
}

export default function WorkSummary({summary, title = 'Work summary'}: {
    summary: WorkInboxSummary;
    title?: string;
}) {
    return <section className="work-summary" aria-label={title}>
        <header><h3>{title}</h3><small>{workSummaryScopeLabel(summary)}</small></header>
        <WorkSummaryBody summary={summary}/>
    </section>;
}
