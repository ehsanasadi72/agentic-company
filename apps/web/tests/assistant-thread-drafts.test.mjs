import test from 'node:test';
import assert from 'node:assert/strict';
import {assistantThreadDrafts} from '../src/assistantThreadDrafts.ts';
import {invalidateReadContext} from '../src/pendingReads.ts';

test('private conversation drafts survive navigation within one access context', () => {
  const drafts = assistantThreadDrafts('user', 'workspace');
  drafts.set('first', {text:'first change', pending:{request_id:'retry'}});
  drafts.set('second', {text:'different request'});
  assert.equal(assistantThreadDrafts('user', 'workspace').get('first').pending.request_id, 'retry');
  assert.equal(assistantThreadDrafts('user', 'workspace').get('second').text, 'different request');
});

test('changing workspace, identity or session clears the previous private draft', () => {
  for (const [identity, workspace, reset] of [['user','other',false], ['next user','workspace',false], ['user','workspace',true]]) {
    const previous = assistantThreadDrafts('user', 'workspace');
    previous.set('first', {text:'private draft'});
    if (reset) invalidateReadContext();
    assert.equal(assistantThreadDrafts(identity, workspace).size, 0);
    assert.equal(previous.size, 0);
    assert.equal(assistantThreadDrafts('user', 'workspace').size, 0);
  }
});
