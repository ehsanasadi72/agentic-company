import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';

const modules = new Map();
function load(name) {
  if (modules.has(name)) return modules.get(name);
  const source = readFileSync(new URL(`../src/${name}.ts`, import.meta.url), 'utf8');
  const output = ts.transpileModule(source, {compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  }}).outputText;
  const module = {exports: {}};
  new Function('exports', 'module', 'require', output)(module.exports, module, dependency => {
    assert.ok(dependency.startsWith('./'), `Unexpected dependency ${dependency}`);
    return load(dependency.slice(2));
  });
  modules.set(name, module.exports);
  return module.exports;
}
const {projectHomeOverview, currentHomeSource, homeSourceState, homeTaskPath} = load('homeOverview');
const wid = 'workspace-1';
const ready = value => ({workspaceId: wid, context: 'read-1', state: 'ready', value});
const task = (id, extra = {}) => ({id, kind: 'standalone', mission_id: null, title: `Task ${id}`,
  expected_result: `Expected result ${id}`, state: 'pending', owner_type: 'human',
  owner_agent_id: null, owner_is_current_user: true, priority: 'normal', due_on: null,
  created_at: '2026-11-30T00:00:00Z', ...extra});
const mission = (id, extra = {}) => ({id, workspace_id: wid, objective: `Outcome ${id}`, state: 'draft',
  attempts: 0, error_code: null, proposal: null, ...extra});
const agent = (id, extra = {}) => ({id, workspace_id: wid, name: `Agent ${id}`, role: 'Researcher',
  enabled: true, capabilities: [], skills: [], model_profile: null, version: 1, ...extra});
const project = (id, extra = {}) => ({id, workspace_id: wid, name: `Project ${id}`, status: 'active',
  mission_ids: [], task_ids: [], ...extra});
function fixture(extra = {}) {
  return {reviews: ready({items: [], total: 0, offset: 0, truncated: false, release_ready: false}),
    tasks: ready({items: [], next_cursor: null}), agents: ready([]), missions: ready([]),
    resources: ready({my_conversations: 0, standalone_tasks: 0, visible_knowledge_sources: 0, work_projects: []}),
    context: 'read-1', canRead: true, canReview: true, archived: false, ...extra};
}

test('old workspace response envelopes never populate cards, counts, or personal work', () => {
  const input = fixture({tasks: ready({items: [task('private')], next_cursor: null}),
    reviews: ready({items: [], total: 42}), agents: ready([agent('private')]),
    missions: ready([mission('private')]),
    resources: ready({work_projects: [project('private')], visible_knowledge_sources: 42})});
  const result = projectHomeOverview('different-workspace', input);
  assert.deepEqual(result.cards, []);
  assert.deepEqual(result.personalTasks, []);
  assert.deepEqual(result.agents, []);
  assert.equal(result.reviewCount, null);
  assert.equal(result.resources, null);
  assert.equal(homeSourceState('different-workspace', input.tasks), 'loading');
  assert.equal(currentHomeSource('different-workspace', input.reviews), null);
});

test('loading, stale, failed, and forbidden sources suppress their retained values', () => {
  for (const state of ['loading', 'stale', 'error', 'forbidden']) {
    const input = fixture({tasks: {...ready({items: [task('old')], next_cursor: null}), state},
      reviews: {...ready({items: [], total: 9}), state}, missions: {...ready([mission('old')]), state},
      resources: {...ready({work_projects: [project('old')]}), state}, agents: {...ready([agent('old')]), state}});
    const result = projectHomeOverview(wid, input);
    assert.deepEqual(result.cards, [], state);
    assert.deepEqual(result.personalTasks, [], state);
    assert.deepEqual(result.agents, [], state);
    assert.equal(result.reviewCount, null, state);
    assert.doesNotMatch(result.subtitle, /No decisions|9 decisions/, state);
  }
});

test('review subtitle uses authoritative total, not the first page length or a fabricated draft count', () => {
  const result = projectHomeOverview(wid, fixture({reviews: ready({items: [{title: 'First decision'}],
    total: 19, offset: 0, truncated: true, release_ready: false})}));
  assert.equal(result.reviewCount, 19);
  assert.match(result.subtitle, /^19 decisions are waiting/);
  assert.doesNotMatch(result.subtitle, /draft|approved|release ready/);
  const denied = projectHomeOverview(wid, fixture({canReview: false, reviews: ready({items: [], total: 19})}));
  assert.equal(denied.reviewCount, null);
  assert.doesNotMatch(denied.subtitle, /19|queue is clear|No decisions/);
});

test('the zero-review message requires a current accessible successful response', () => {
  assert.match(projectHomeOverview(wid, fixture()).subtitle, /^No decisions are waiting/);
  const archived = projectHomeOverview(wid, fixture({archived: true}));
  assert.match(archived.subtitle, /archived/);
  assert.doesNotMatch(archived.subtitle, /start something new/);
});

test('personal queue contains only this human owner’s open work without corrupting shared task source', () => {
  const tasks = [task('mine'), task('other', {owner_is_current_user: false}),
    task('agent', {owner_type: 'agent', owner_agent_id: 'a', owner_is_current_user: true}),
    task('none', {owner_type: 'unassigned', owner_is_current_user: false}),
    task('reported', {state: 'human_reported_done'}), task('advice', {state: 'reviewed'}),
    task('blocked', {state: 'blocked'})];
  const result = projectHomeOverview(wid, fixture({tasks: ready({items: tasks, next_cursor: 'next-page'})}));
  assert.deepEqual(result.personalTasks.map(item => item.id), ['blocked', 'mine']);
  assert.equal(result.personalTaskCount, 2);
  assert.equal(result.taskPagePartial, true);
  assert.deepEqual(result.tasks, tasks, 'the shared scope must remain complete for cards/maps');
});

test('a personal preview limit retains its exact loaded count', () => {
  const result = projectHomeOverview(wid, fixture({tasks: ready({items: Array.from({length: 8}, (_, i) => task(`t${i}`)), next_cursor: null})}));
  assert.equal(result.personalTasks.length, 4);
  assert.equal(result.personalTaskCount, 8);
  assert.equal(result.taskPagePartial, false);
});

test('mission cards use real proposal text and preserve plan/evidence state meanings', () => {
  const result = projectHomeOverview(wid, fixture({missions: ready([
    mission('draft'), mission('review', {state: 'review_ready'}),
    mission('proposal', {state: 'proposed', proposal: {summary: 'Compare the actual source notes.', steps: [], acceptance_criteria: [], open_questions: []}}),
  ])}));
  assert.deepEqual(result.cards.map(card => card.id), ['review', 'proposal']);
  assert.equal(result.cards[0].status, 'Evidence needs review');
  assert.equal(result.cards[0].outcomeLabel, 'Next step');
  assert.equal(result.cards[1].status, 'Plan needs review');
  assert.equal(result.cards[1].outcome, 'Compare the actual source notes.');
  assert.equal(result.cards[1].outcomeLabel, 'Current plan');
  assert.equal(result.cards[1].taskLabel, '0 loaded tasks');
  assert.equal('artifact' in result.cards[1], false);
  assert.equal('release_ready' in result.cards[1], false);
});

test('project fallback exposes expected results and all loaded linked owners, not only its first task', () => {
  const tasks = [task('done', {state: 'human_reported_done'}),
    task('next', {expected_result: 'A short release brief using the supplied checks.', owner_type: 'agent', owner_agent_id: 'writer', owner_is_current_user: false}),
    task('foreign-owner', {owner_type: 'agent', owner_agent_id: 'foreign', owner_is_current_user: false})];
  const result = projectHomeOverview(wid, fixture({tasks: ready({items: tasks, next_cursor: 'more'}),
    agents: ready([agent('writer', {name: '\u0646\u0648\u06cc\u0633\u0646\u062f\u0647'}), agent('foreign', {workspace_id: 'other'})]),
    resources: ready({work_projects: [project('release', {task_ids: tasks.map(item => item.id)}), project('other', {workspace_id: 'other'})], project_preview_truncated: true})}));
  assert.equal(result.cards.length, 1);
  assert.equal(result.cards[0].description, 'Task next');
  assert.equal(result.cards[0].outcome, 'A short release brief using the supplied checks.');
  assert.equal(result.cards[0].taskLabel, '3 loaded tasks');
  assert.deepEqual(result.cards[0].participants, [{id: 'current-user', name: 'You'}, {id: 'writer', name: '\u0646\u0648\u06cc\u0633\u0646\u062f\u0647'}]);
  assert.equal(result.projectPreviewPartial, true);
});

test('foreign missions and archived projects are not projected even in an otherwise current source', () => {
  const result = projectHomeOverview(wid, fixture({missions: ready([mission('foreign', {workspace_id: 'other'})]),
    resources: ready({work_projects: [project('old', {status: 'archived'}), project('foreign', {workspace_id: 'other'})]})}));
  assert.deepEqual(result.cards, []);
});

test('unavailable tasks cannot turn a mission into a zero-task or unassigned claim', () => {
  const result = projectHomeOverview(wid, fixture({missions: ready([mission('valid')]),
    tasks: {workspaceId: wid, context: 'read-1', state: 'error', value: null}}));
  assert.equal(result.cards.length, 1);
  assert.equal(result.cards[0].taskLabel, 'Task details unavailable');
  assert.deepEqual(result.cards[0].participants, []);
});

test('standalone completion and QA remain separate recorded facts', () => {
  const result = projectHomeOverview(wid, fixture({tasks: ready({items: [task('report', {
    state: 'human_reported_done', functional_qa: {state: 'review_accepted', verdict: 'accepted', revision: 'v1'},
  })], next_cursor: null})}));
  assert.equal(result.cards[0].status, 'Completion reported · QA accepted');
  assert.doesNotMatch(result.cards[0].status, /released|published|deployed|verified completion/i);
});

test('ordinary task and mission links retain their route and safely encode ids', () => {
  assert.equal(homeTaskPath('w / 1', task('t / 1')), '/workspaces/w%20%2F%201/tasks/t%20%2F%201');
  assert.equal(homeTaskPath(wid, task('t', {kind: 'mission', mission_id: 'm / 1'})), '/workspaces/workspace-1/missions/m%20%2F%201/tasks/t');
});

test('a capability check hides all retained content immediately, including counts and roster', () => {
  const result = projectHomeOverview(wid, fixture({canRead: false, tasks: ready({items: [task('private')], next_cursor: null}),
    missions: ready([mission('private')]), agents: ready([agent('private')]), reviews: ready({total: 8, items: []})}));
  assert.deepEqual(result.cards, []);
  assert.deepEqual(result.agents, []);
  assert.deepEqual(result.personalTasks, []);
  assert.equal(result.resources, null);
  assert.equal(result.reviewCount, null);
  assert.match(result.subtitle, /Checking workspace access/);
});

test('a restored capability cannot resurrect evidence from the preceding access epoch', () => {
  const input = fixture({context: 'read-2', missions: ready([mission('old')]),
    tasks: ready({items: [task('old')], next_cursor: null}), agents: ready([agent('old')]), reviews: ready({total: 12, items: []})});
  const result = projectHomeOverview(wid, input);
  assert.equal(homeSourceState(wid, input.tasks, 'read-2'), 'stale');
  assert.equal(currentHomeSource(wid, input.reviews, 'read-2'), null);
  assert.deepEqual(result.cards, []);
  assert.deepEqual(result.personalTasks, []);
  assert.deepEqual(result.agents, []);
  assert.equal(result.resources, null);
  assert.equal(result.reviewCount, null);
});
