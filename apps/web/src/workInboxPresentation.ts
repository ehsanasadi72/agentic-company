import type { WorkInboxFilters, WorkInboxSummary } from './api';

/** Never label a bounded scan as the workspace-wide total. */
export function workSummaryScopeLabel(summary: WorkInboxSummary): string {
    if (summary.complete && summary.total !== null) {
        return `${summary.total} matching ${summary.total === 1 ? 'task' : 'tasks'} in this view`;
    }
    const matchedCount = summary.matched_count;
    if (typeof matchedCount !== 'number' || !Number.isFinite(matchedCount)) {
        // Older bounded-summary projections only exposed the scanned count.
        const scannedCount = summary.scanned_count;
        return `Checked ${scannedCount} matching ${scannedCount === 1 ? 'task' : 'tasks'}; more may exist. Counts are not workspace totals.`;
    }
    return `Checked ${summary.scanned_count} tasks; ${matchedCount} match this view. More may exist; counts are not workspace totals.`;
}

/** Report observed run states only; an assigned or enabled profile is not a running Agent. */
export function workSummaryAgentActivity(summary: WorkInboxSummary): string {
    if (!summary.model_runs.available) return 'Private model-run counts are unavailable for this identity.';
    const assigned = summary.assigned_agent_profiles.length;
    if (!assigned) return 'No agent profiles are assigned in this view.';
    const {queued, dispatching, unknown} = summary.model_runs.state_counts;
    return `${assigned} assigned agent ${assigned === 1 ? 'profile' : 'profiles'} · ${queued} queued · ${dispatching} dispatching · ${unknown} unknown ${unknown === 1 ? 'outcome' : 'outcomes'}`;
}

export type WorkQuickView = 'all' | 'mine' | 'attention';
export type WorkFilterKey = keyof WorkInboxFilters;

/** Capability identity changes even when a refresh returns the same role values. */
export type WorkReadScope = {key: string; access: object | null; epoch: number; context: number};
export type WorkSnapshot<T> = {scope: WorkReadScope; value: T};

export function workReadScopeMatches(snapshot: WorkReadScope | null, current: WorkReadScope): boolean {
    return !!current.access && !!snapshot && snapshot.key === current.key
        && snapshot.access === current.access && snapshot.epoch === current.epoch
        && snapshot.context === current.context;
}

export function currentWorkSnapshot<T>(snapshot: WorkSnapshot<T> | null, current: WorkReadScope): T | null {
    return snapshot && workReadScopeMatches(snapshot.scope, current) ? snapshot.value : null;
}

export function retainWorkAfterFailure(status: number | undefined, snapshot: WorkReadScope | null, current: WorkReadScope): boolean {
    return status !== undefined && status >= 500 && status < 600 && workReadScopeMatches(snapshot, current);
}

/** Keep the applied query compact without changing the server's filter semantics. */
export function normalizeWorkFilters(filters: WorkInboxFilters): WorkInboxFilters {
    const normalized: WorkInboxFilters = {};
    if (filters.kind) normalized.kind = filters.kind;
    if (filters.owner) normalized.owner = filters.owner;
    if (filters.project_id) normalized.project_id = filters.project_id;
    if (filters.tag?.trim()) normalized.tag = filters.tag.trim();
    if (filters.q?.trim()) normalized.q = filters.q.trim();
    if (filters.attention) normalized.attention = filters.attention;
    return normalized;
}

export function workQuickView(filters: WorkInboxFilters): WorkQuickView | null {
    if (filters.attention === 'true') return 'attention';
    if (filters.owner === 'mine') return 'mine';
    return filters.owner ? null : 'all';
}

/** Quick views replace one another; project, type, tag, and search stay applied. */
export function selectWorkQuickView(filters: WorkInboxFilters, view: WorkQuickView): WorkInboxFilters {
    const next = { ...filters };
    delete next.owner;
    delete next.attention;
    if (view === 'mine') next.owner = 'mine';
    if (view === 'attention') next.attention = 'true';
    return normalizeWorkFilters(next);
}

export function removeWorkFilter(filters: WorkInboxFilters, key: WorkFilterKey): WorkInboxFilters {
    const next = { ...filters };
    delete next[key];
    return next;
}

export function workFilterChips(filters: WorkInboxFilters, projects: ReadonlyArray<{id: string; name: string}>) {
    const chips: {key: WorkFilterKey; label: string}[] = [];
    if (filters.q) chips.push({key: 'q', label: `Search: ${filters.q}`});
    if (filters.kind) chips.push({key: 'kind', label: filters.kind === 'mission' ? 'Mission tasks' : 'Standalone tasks'});
    if (filters.owner) chips.push({key: 'owner', label: {mine: 'My tasks', agent: 'Agent tasks', unassigned: 'Unassigned'}[filters.owner]});
    if (filters.attention) chips.push({key: 'attention', label: 'Needs attention'});
    if (filters.project_id) chips.push({key: 'project_id', label: `Project: ${projects.find(project => project.id === filters.project_id)?.name ?? 'Selected project'}`});
    if (filters.tag) chips.push({key: 'tag', label: `Tag: ${filters.tag}`});
    return chips;
}

/** A cursor means more server results can exist, even when this page is empty. */
export function workInboxResultState({loading, error, forbidden, itemCount, cursor}: {
    loading: boolean;
    error: boolean;
    forbidden: boolean;
    itemCount: number;
    cursor: string | null;
}): 'loading' | 'error' | 'forbidden' | 'ready' | 'partial' | 'empty' {
    if (forbidden) return 'forbidden';
    if (error) return 'error';
    if (loading) return 'loading';
    if (itemCount) return 'ready';
    return cursor ? 'partial' : 'empty';
}
