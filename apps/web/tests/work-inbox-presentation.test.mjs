import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript';

const source = readFileSync(new URL('../src/workInboxPresentation.ts', import.meta.url), 'utf8');
const output = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const helperModule = { exports: {} };
new Function('exports', 'module', 'require', output)(helperModule.exports, helperModule, name => {
  throw new Error('Unexpected runtime dependency: ' + name);
});
const {
  normalizeWorkFilters, selectWorkQuickView, workQuickView,
  removeWorkFilter, workFilterChips, workInboxResultState,
  currentWorkSnapshot, workReadScopeMatches, retainWorkAfterFailure,
  workSummaryScopeLabel, workSummaryAgentActivity,
} = helperModule.exports;

test('quick views replace ownership and attention without dropping the applied search or project', () => {
  const original = Object.freeze({
    owner: 'agent', attention: 'true', kind: 'mission',
    q: 'release brief', project_id: 'project-2', tag: 'launch',
  });
  const common = { kind: 'mission', q: 'release brief', project_id: 'project-2', tag: 'launch' };
  assert.deepEqual(selectWorkQuickView(original, 'all'), common);
  assert.deepEqual(selectWorkQuickView(original, 'mine'), { ...common, owner: 'mine' });
  assert.deepEqual(selectWorkQuickView(original, 'attention'), { ...common, attention: 'true' });
  assert.equal(original.owner, 'agent');
  assert.equal(original.attention, 'true');
});

test('advanced ownership can combine with attention without claiming All tasks is selected', () => {
  assert.equal(workQuickView({}), 'all');
  assert.equal(workQuickView({ q: 'release', project_id: 'project-2' }), 'all');
  assert.equal(workQuickView({ owner: 'mine' }), 'mine');
  assert.equal(workQuickView({ owner: 'agent' }), null);
  assert.equal(workQuickView({ owner: 'unassigned' }), null);
  assert.equal(workQuickView({ attention: 'true', owner: 'mine' }), 'attention');
  assert.deepEqual(normalizeWorkFilters({ attention: 'true', owner: 'agent' }), {
    attention: 'true', owner: 'agent',
  });
});

test('search and tag normalization preserves content and removes cleared fields', () => {
  assert.deepEqual(normalizeWorkFilters({
    q: '  \u0628\u0627\u0632\u0628\u06cc\u0646\u06cc Release  ', tag: '  release-v2  ', project_id: 'project-2',
    owner: 'mine', kind: 'mission', attention: 'true',
  }), {
    q: '\u0628\u0627\u0632\u0628\u06cc\u0646\u06cc Release', tag: 'release-v2', project_id: 'project-2',
    owner: 'mine', kind: 'mission', attention: 'true',
  });
  assert.deepEqual(normalizeWorkFilters({ q: '   ', tag: '\t', project_id: '', kind: '', owner: '' }), {});
});

test('removing one applied filter leaves every other applied condition intact', () => {
  const filters = Object.freeze({
    owner: 'mine', attention: 'true', q: 'release',
    kind: 'standalone', project_id: 'project-2', tag: 'launch',
  });
  for (const key of Object.keys(filters)) {
    const expected = { ...filters };
    delete expected[key];
    assert.deepEqual(removeWorkFilter(filters, key), expected);
  }
  assert.deepEqual(removeWorkFilter(filters, 'missing'), filters);
});

test('applied filter chips expose exact user text and current project labels', () => {
  const chips = workFilterChips({
    q: '\u0628\u0631\u0631\u0633\u06cc Release', kind: 'mission', owner: 'agent',
    attention: 'true', project_id: 'project-2', tag: 'Team/Design',
  }, [{ id: 'project-2', name: 'Release / \u0646\u0633\u062e\u0647 \u062c\u062f\u06cc\u062f' }]);
  assert.deepEqual(chips, [
    { key: 'q', label: 'Search: \u0628\u0631\u0631\u0633\u06cc Release' },
    { key: 'kind', label: 'Mission tasks' },
    { key: 'owner', label: 'Agent tasks' },
    { key: 'attention', label: 'Needs attention' },
    { key: 'project_id', label: 'Project: Release / \u0646\u0633\u062e\u0647 \u062c\u062f\u06cc\u062f' },
    { key: 'tag', label: 'Tag: Team/Design' },
  ]);
  assert.deepEqual(workFilterChips({}, [{ id: 'project-2', name: 'Unapplied project' }]), []);
});

test('an unloaded project choice still has a removable filter without displaying a raw ID', () => {
  const filters = { project_id: 'not-in-the-first-project-page' };
  assert.deepEqual(workFilterChips(filters, []), [
    { key: 'project_id', label: 'Project: Selected project' },
  ]);
  assert.deepEqual(removeWorkFilter(filters, 'project_id'), {});
});

const result = (overrides = {}) => workInboxResultState({
  loading: false, error: false, forbidden: false, itemCount: 0, cursor: null, ...overrides,
});

test('an empty server page with a continuation cursor never becomes a false empty state', () => {
  assert.equal(result({ cursor: 'next-page' }), 'partial');
  assert.equal(result({ cursor: 'next-page', loading: true }), 'loading');
  assert.equal(result({ cursor: 'next-page', itemCount: 2 }), 'ready');
  assert.equal(result({ itemCount: 2 }), 'ready');
  assert.equal(result(), 'empty');
});

test('loading, failed reads and forbidden reads cannot announce that the workspace has no tasks', () => {
  assert.equal(result({ loading: true }), 'loading');
  assert.equal(result({ error: true }), 'error');
  assert.equal(result({ error: true, itemCount: 10 }), 'error');
  assert.equal(result({ forbidden: true, error: true }), 'forbidden');
  assert.equal(result({ forbidden: true, itemCount: 10 }), 'forbidden');
  assert.equal(result({ loading: true, itemCount: 10 }), 'loading');
});

const access = Object.freeze({ role: 'editor', edit: true, review: false, manage: false });
const scope = Object.freeze({ key: 'identity-a:workspace-a', access, epoch: 1, context: 3 });
const privateData = Object.freeze({ items: ['private-task'], cursor: 'page-2' });
const snapshot = Object.freeze({ scope, value: privateData });

test('loaded Work data becomes unavailable immediately when access is being checked', () => {
  assert.equal(currentWorkSnapshot(snapshot, scope), privateData);
  assert.equal(currentWorkSnapshot(snapshot, { ...scope, access: null }), null);
  assert.equal(workReadScopeMatches(scope, { ...scope, access: null }), false);
  assert.equal(currentWorkSnapshot(null, scope), null);
});

test('a direct capability refresh rejects old data even when it returns identical role values', () => {
  const refreshedAccess = { ...access };
  assert.notEqual(refreshedAccess, access);
  assert.deepEqual(refreshedAccess, access);
  assert.equal(currentWorkSnapshot(snapshot, { ...scope, access: refreshedAccess }), null);
  const nextScope = { ...scope, access: refreshedAccess, epoch: 2 };
  assert.equal(currentWorkSnapshot({ scope: nextScope, value: privateData }, nextScope), privateData);
});

test('access epochs and read context changes reject outstanding responses and stored metadata', () => {
  for (const current of [
    { ...scope, epoch: scope.epoch + 1 },
    { ...scope, context: scope.context + 1 },
    { ...scope, epoch: scope.epoch + 2 },
  ]) {
    assert.equal(workReadScopeMatches(scope, current), false);
    assert.equal(currentWorkSnapshot(snapshot, current), null);
    // Restoring the same capability object cannot resurrect the previous epoch.
    assert.equal(currentWorkSnapshot({ scope, value: ['late project', 'late tag', 'late agent'] }, current), null);
  }
});

test('a snapshot cannot cross account, workspace or attention-queue scope', () => {
  for (const key of ['identity-b:workspace-a', 'identity-a:workspace-b', 'identity-a:workspace-a:attention']) {
    assert.equal(currentWorkSnapshot(snapshot, { ...scope, key }), null);
    assert.equal(workReadScopeMatches(scope, { ...scope, key }), false);
  }
});

test('only same-context HTTP server failures may retain previously loaded Work data', () => {
  for (const status of [500, 502, 503, 599]) assert.equal(retainWorkAfterFailure(status, scope, scope), true);
  for (const status of [undefined, 0, 200, 400, 401, 403, 404, 409, 429, 600]) {
    assert.equal(retainWorkAfterFailure(status, scope, scope), false);
  }
  assert.equal(retainWorkAfterFailure(503, null, scope), false);
  for (const current of [
    { ...scope, access: null }, { ...scope, access: { ...access } },
    { ...scope, epoch: 2 }, { ...scope, context: 4 }, { ...scope, key: 'another-scope' },
  ]) assert.equal(retainWorkAfterFailure(503, scope, current), false);
});

const summaryFixture = (overrides = {}) => ({
  complete: false,
  total: null,
  scanned_count: 200,
  assigned_agent_profiles: [{agent_id: 'idle-agent', enabled: true, task_count: 2}],
  model_runs: {available: true, state_counts: {
    queued: 2, dispatching: 1, unknown: 1, completed: 3, cancelled: 0, other: 0,
  }},
  ...overrides,
});

test('bounded Work summaries never claim a workspace-wide total', () => {
  assert.equal(workSummaryScopeLabel(summaryFixture()),
    'Checked 200 matching tasks; more may exist. Counts are not workspace totals.');
  assert.equal(workSummaryScopeLabel(summaryFixture({complete: true, total: 1, scanned_count: 1})),
    '1 matching task in this view');
  assert.equal(workSummaryScopeLabel(summaryFixture({complete: true, total: 3, scanned_count: 3})),
    '3 matching tasks in this view');
});

test('Agent activity counts only recorded runs and does not call an idle profile running', () => {
  assert.equal(workSummaryAgentActivity(summaryFixture()),
    '1 assigned agent profile · 2 queued · 1 dispatching · 1 unknown outcome');
  assert.doesNotMatch(workSummaryAgentActivity(summaryFixture()), /running/i);
  assert.equal(workSummaryAgentActivity(summaryFixture({
    assigned_agent_profiles: [{agent_id: 'idle-agent', enabled: true, task_count: 0}],
    model_runs: {available: true, state_counts: {
      queued: 0, dispatching: 0, unknown: 0, completed: 0, cancelled: 0, other: 0,
    }},
  })), '1 assigned agent profile · 0 queued · 0 dispatching · 0 unknown outcomes');
  assert.equal(workSummaryAgentActivity(summaryFixture({assigned_agent_profiles: []})),
    'No agent profiles are assigned in this view.');
  assert.equal(workSummaryAgentActivity(summaryFixture({
    model_runs: {available: false, state_counts: {
      queued: 0, dispatching: 0, unknown: 0, completed: 0, cancelled: 0, other: 0,
    }},
  })), 'Private model-run counts are unavailable for this identity.');
});
