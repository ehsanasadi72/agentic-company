import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';

const source = readFileSync(new URL('../src/missionResults.ts', import.meta.url), 'utf8');
const output = ts.transpileModule(source, {compilerOptions: {module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022}}).outputText;
const module = {exports: {}};
new Function('exports', 'module', output)(module.exports, module);
const {projectMissionResults, recordedResultState} = module.exports;
const task = {id: 'task', workspace_id: 'workspace', mission_id: 'mission', plan_sha256: 'plan', title: 'Prepare a brief',
  version: 4, state: 'review_ready', owner_agent_id: 'owner', evidence_kind: 'consultation', evidence_ref_id: 'response',
  evidence_sha256: 'a'.repeat(64), work_reports: []};
const advice = {id: 'response', mission_id: 'mission', from_agent_id: 'owner', to_agent_id: 'researcher',
  response: '## Source review\nRecorded advice.', state: 'responded'};
const report = {id: 'report', kind: 'local_validation', summary: 'Two local checks passed.',
  created_at: '2026-11-29T13:00:00Z', task_version: 3, artifact_sha256: 'b'.repeat(64),
  artifact: {id: 'artifact', filename: 'local-report.txt'}};
const project = (tasks = [task], collaborations = [advice], extra = {}) => projectMissionResults({
  workspaceId: 'workspace', missionId: 'mission', planSha: 'plan', tasks, collaborations, ...extra,
});

test('results require the exact workspace, mission and current plan', () => {
  const result = project([
    {...task, id: 'foreign-workspace', workspace_id: 'other'},
    {...task, id: 'foreign-mission', mission_id: 'other'},
    {...task, id: 'old-plan', plan_sha256: 'older'}, task,
  ]);
  assert.equal(result.results.length, 1);
  assert.equal(result.results[0].taskId, 'task');
  assert.equal(result.earlierPlanTasks, 1);
  assert.equal(project([task], [advice], {planSha: null}).results.length, 0);
});

test('advice must resolve its evidence reference, mission and originating owner', () => {
  for (const wrong of [{...advice, id: 'other'}, {...advice, mission_id: 'other'}, {...advice, from_agent_id: 'other'}, {...advice, response: null}]) {
    assert.deepEqual(project([task], [wrong]), {results: [], unresolved: 1, earlierPlanTasks: 0});
  }
  assert.equal(project([{...task, evidence_sha256: null}]).results.length, 0);
});

test('recorded text and actual consulted agent survive projection without a fictional document revision', () => {
  const result = project().results[0];
  assert.equal(result.body, advice.response);
  assert.equal(result.taskVersion, 4);
  assert.equal(result.evidenceHash, task.evidence_sha256);
  assert.equal(result.contributorId, 'researcher');
  assert.equal(result.artifact, null);
  assert.equal(result.recordedAt, null);
});

test('reviewed advice and local reports do not become independent QA or completed deliverables', () => {
  const results = project([{...task, state: 'reviewed', work_reports: [report]}]).results;
  assert.deepEqual(recordedResultState(results.find(item => item.kind === 'advice')), {label: 'Advice reviewed', tone: 'neutral'});
  assert.deepEqual(recordedResultState(results.find(item => item.kind === 'local_validation')), {label: 'Report recorded', tone: 'neutral'});
  const recorded = results.find(item => item.kind === 'local_validation');
  assert.equal(recorded.taskVersion, 3);
  assert.deepEqual(recorded.artifact, report.artifact);
});

test('waiting advice leads; duplicate tasks/reports and invalid future report versions are excluded', () => {
  const tasks = [{...task, work_reports: [report, report, {...report, id: 'future', task_version: 5}]}, task];
  const result = project(tasks);
  assert.equal(result.results.length, 2);
  assert.equal(result.results[0].kind, 'advice');
  assert.equal(result.unresolved, 1);
  assert.deepEqual(recordedResultState(result.results[0]), {label: 'Advice needs review', tone: 'warning'});
});

test('an unattached report stays inspectable without inventing a download or author', () => {
  const result = project([{...task, evidence_kind: null, work_reports: [{...report, artifact: null}]}], []).results[0];
  assert.equal(result.artifact, null);
  assert.equal(result.contributorId, null);
  assert.equal(result.body, report.summary);
});
