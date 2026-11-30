import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';

const source = readFileSync(new URL('../src/readinessSnapshot.ts', import.meta.url), 'utf8');
const output = ts.transpileModule(source, {
  compilerOptions: {module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022},
}).outputText;
const helperModule = {exports: {}};
new Function('exports', 'module', output)(helperModule.exports, helperModule);
const {createReadinessGuard} = helperModule.exports;

const access = Object.freeze({edit: true, review: false, manage: false});
const scope = Object.freeze({workspaceId: 'workspace-a', conversationId: 'conversation-a',
  turnId: 'saved-turn-a', outputTokens: 512, access, context: 1});
const ready = Object.freeze({ready: true, context_sha256: 'context-a', capacity_revision: 2,
  price_revision: 4, max_reservation_microusd: 1000});
const visible = (guard, snapshot, currentScope = scope) =>
  guard.current(snapshot?.request, currentScope) ? snapshot : null;

test('a fresh readiness check immediately retires a previous positive result', () => {
  const guard = createReadinessGuard();
  const previous = {request: guard.begin(scope), data: ready, error: ''};
  assert.equal(visible(guard, previous)?.data, ready);
  const next = guard.begin(scope);
  assert.equal(visible(guard, previous), null);
  assert.equal(guard.current(next, scope), true);
});

test('a failed refresh exposes its error without retaining the preceding ready quote', () => {
  const guard = createReadinessGuard();
  const previous = {request: guard.begin(scope), data: ready, error: ''};
  const failed = {request: guard.begin(scope), data: null, error: 'Setup unavailable'};
  assert.equal(visible(guard, previous), null);
  assert.deepEqual(visible(guard, failed), failed);
  assert.equal(visible(guard, failed).data, null);
});

test('late success and failure cannot replace a newer blocked result', async () => {
  const guard = createReadinessGuard();
  let state = null;
  let success;
  let failure;
  const first = guard.begin(scope);
  const firstRead = new Promise(resolve => {success = resolve;}).then(data => {
    if (guard.current(first, scope)) state = {request: first, data, error: ''};
  });
  const second = guard.begin(scope);
  const secondRead = new Promise((_, reject) => {failure = reject;}).catch(error => {
    if (guard.current(second, scope)) state = {request: second, data: null, error: error.message};
  });
  const latest = guard.begin(scope);
  const blocked = {ready: false, setup_blocker: 'BUDGET_EXHAUSTED'};
  state = {request: latest, data: blocked, error: ''};
  success(ready);
  failure(new Error('Late connection error'));
  await Promise.all([firstRead, secondRead]);
  assert.equal(visible(guard, state).data, blocked);
  assert.equal(visible(guard, state).error, '');
});

test('unresolved access hides all readiness, including previously allowed operator details', () => {
  const guard = createReadinessGuard();
  const previous = {request: guard.begin(scope), data: {...ready, details_available: true}, error: ''};
  const unresolved = {...scope, access: null};
  assert.equal(visible(guard, previous, unresolved), null);
  guard.observe(unresolved);
  guard.observe(scope);
  assert.equal(visible(guard, previous), null, 'restoring the same object cannot restore an older read');
});

test('a direct capability refresh rejects old quotes even when role flags are identical', () => {
  const guard = createReadinessGuard();
  const previous = {request: guard.begin(scope), data: ready, error: ''};
  const refreshed = {...scope, access: {...access}};
  assert.equal(visible(guard, previous, refreshed), null);
  const next = {request: guard.begin(refreshed), data: {ready: false, details_available: false}, error: ''};
  assert.equal(visible(guard, next, refreshed).data.details_available, false);
});

test('workspace, conversation, turn and response-limit changes require their own quote', () => {
  for (const change of [
    {workspaceId: 'workspace-b'}, {conversationId: 'conversation-b'},
    {turnId: 'saved-turn-b'}, {outputTokens: 1024}, {outputTokens: undefined},
  ]) {
    const guard = createReadinessGuard();
    const previous = {request: guard.begin(scope), data: ready, error: ''};
    const changed = {...scope, ...change};
    assert.equal(visible(guard, previous, changed), null);
    guard.observe(changed);
    guard.observe(scope);
    assert.equal(visible(guard, previous), null, 'changing back cannot resurrect a retired quote');
  }
});

test('read-context invalidation blocks a confirmation before any replacement render', () => {
  const guard = createReadinessGuard();
  const request = guard.begin(scope);
  assert.equal(guard.current(request, {...scope, context: 2}), false);
});

test('permission/session events and unmount retire reads even before access props change', async () => {
  for (const reason of ['permissions-refresh', 'session-expired', 'unmount']) {
    const guard = createReadinessGuard();
    const request = guard.begin(scope);
    let publishCount = 0;
    const lateRead = Promise.resolve(ready).then(() => {
      if (guard.current(request, scope)) publishCount++;
    });
    guard.invalidate();
    await lateRead;
    assert.equal(publishCount, 0, reason);
    assert.equal(guard.current(request, scope), false, reason);
  }
});

test('a failed start retires its positive quote without creating a different saved request', () => {
  const guard = createReadinessGuard();
  const original = guard.begin(scope);
  const failed = guard.begin(scope);
  assert.equal(guard.current(original, scope), false);
  assert.equal(guard.current(failed, scope), true);
  assert.equal(failed.scope.turnId, original.scope.turnId);
  assert.equal(failed.scope.conversationId, original.scope.conversationId);
});
