import type {OrgAgent, TaskOwnerIssue, WorkInboxItem} from './api';

export const boardColumns = [
    ['todo', 'To do'],
    ['progress', 'In progress'],
    ['review', 'Review'],
    ['attention', 'Needs attention'],
    ['outcomes', 'Recorded outcomes'],
] as const;

export type BoardColumn = typeof boardColumns[number][0];

export const waitingForPrerequisites = 'Waiting for prerequisites';

export function workCardState(state: string, unfinishedPrerequisites = 0): {column: BoardColumn; label: string} {
    if (unfinishedPrerequisites > 0 && (state === 'pending' || state === 'human_in_progress'))
        return {column:'attention', label:waitingForPrerequisites};
    switch (state) {
        case 'pending': return {column:'todo', label:'Pending'};
        case 'active': return {column:'progress', label:'Task started'};
        case 'human_in_progress': return {column:'progress', label:'Manual work in progress'};
        case 'review_ready': return {column:'review', label:'Advice needs review'};
        case 'reviewed': return {column:'outcomes', label:'Advice reviewed'};
        case 'human_reported_done': return {column:'outcomes', label:'Completion reported'};
        case 'needs_changes': return {column:'attention', label:'Changes requested'};
        case 'blocked': return {column:'attention', label:'Blocked'};
        default: return {column:'attention', label:'Status needs inspection'};
    }
}

export function ownerIssueLabel(issue: TaskOwnerIssue) {
    const skills = issue.required_capabilities.map(value => value.replaceAll('_', ' ')).join(', ');
    if (issue.code === 'missing_capability') return skills ? `Needs ${skills} agent` : 'Needs an enabled agent';
    if (issue.code === 'review_owner') return 'Check assigned agent';
    return 'Assign an accountable owner';
}

export function taskPlanStatus(readiness?: string | null): {column: BoardColumn; label: string} | null {
    switch (readiness) {
        case 'earlier_plan': return {column:'attention', label:'Earlier plan version'};
        case 'plan_review': return {column:'attention', label:'Plan needs approval'};
        case 'attempts_exhausted': return {column:'attention', label:'Attempt limit reached'};
        default: return null;
    }
}

export function workItemStatus(item: WorkInboxItem): {column: BoardColumn; label: string; qaLabel?: string} {
    const status = taskPlanStatus(item.work_readiness) ?? (item.owner_issue
        ? {column: 'attention' as const, label: ownerIssueLabel(item.owner_issue)}
        : item.work_readiness === 'ready_to_start' ? {column:'todo' as const, label:'Ready for a bounded start'}
        : workCardState(item.state, item.unfinished_prerequisites));
    const qa = functionalQAState(item.functional_qa?.state);
    return qa ? {...status, column:qa.column ?? status.column, qaLabel:qa.label} : status;
}

export function functionalQAState(state?: string): {column?: BoardColumn; label:string} | null {
    switch (state) {
        case 'functional_qa_ready_for_independent_review': return {column:'review', label:'QA awaiting independent review'};
        case 'functional_qa_failed': return {column:'review', label:'QA tests failed · review needed'};
        case 'rework_required': return {column:'attention', label:'QA requested changes'};
        case 'review_accepted': return {label:'QA accepted'};
        case 'queued': return {label:'QA queued'};
        case 'leased': return {label:'QA running'};
        case 'blocked': return {column:'attention', label:'QA blocked'};
        default: return state ? {column:'attention', label:'Inspect QA status'} : null;
    }
}

export function workOwnerLabel(item: WorkInboxItem, agents: OrgAgent[]) {
    if (item.owner_type === 'human') return item.owner_is_current_user ? 'You' : 'Workspace member';
    if (item.owner_type === 'agent') {
        return agents.find(agent => agent.id === item.owner_agent_id)?.name ?? 'Assigned agent';
    }
    return 'Unassigned';
}
