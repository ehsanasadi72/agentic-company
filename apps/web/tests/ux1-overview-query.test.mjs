import test from 'node:test';
import assert from 'node:assert/strict';
import {overviewSearch,readOverviewQuery} from '../src/overviewQuery.ts';

const agent='00000000-0000-4000-8000-000000000123';
test('Overview query accepts only scoped lens and typed entity combinations',()=>{
  assert.deepEqual(readOverviewQuery(`?lens=collaboration&entity=agent:${agent}`),{lens:'collaboration',entityId:`agent:${agent}`});
  assert.deepEqual(readOverviewQuery('?lens=work&entity=task:secret'),{lens:'work',entityId:null});
  assert.deepEqual(readOverviewQuery('?lens=unknown&entity=agent:invalid'),{lens:'structure',entityId:null});
  assert.deepEqual(readOverviewQuery(`?lens=work&entity=task:${agent}`),{lens:'work',entityId:`task:${agent}`});
  assert.deepEqual(readOverviewQuery(`?lens=work&entity=project:${agent}`),{lens:'work',entityId:`project:${agent}`});
  assert.deepEqual(readOverviewQuery(`?lens=work&entity=agent:${agent}`),{lens:'work',entityId:null});
  assert.deepEqual(readOverviewQuery(`?lens=structure&entity=agent:${agent}:extra`),{lens:'structure',entityId:null});
  assert.equal(overviewSearch('structure',`agent:${agent}`),`?lens=structure&entity=agent%3A${agent}`);
  assert.equal(overviewSearch('work',`mission:${agent}`),`?lens=work&entity=mission%3A${agent}`);
  assert.equal(overviewSearch('work',`project:${agent}`),`?lens=work&entity=project%3A${agent}`);
});
