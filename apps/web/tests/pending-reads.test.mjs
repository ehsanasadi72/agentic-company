import test from 'node:test';
import assert from 'node:assert/strict';
import {coalesceRead,forgetPendingReads,invalidateReadContext,readContextVersion} from '../src/pendingReads.ts';

test('concurrent identical reads share only their in-flight operation',async()=>{
  invalidateReadContext();let resolve;let calls=0;
  const load=()=>{calls++;return new Promise(done=>{resolve=done;});};
  const a=coalesceRead('/a',load),b=coalesceRead('/a',load);
  assert.equal(a,b);assert.equal(calls,1);resolve('first');
  assert.equal(await a,'first');assert.equal(await b,'first');
  assert.equal(await coalesceRead('/a',async()=>{calls++;return 'fresh';}),'fresh');
  assert.equal(calls,2);
});
test('scope paths and context epochs never share in-flight reads',async()=>{
  invalidateReadContext();let finish;
  const first=coalesceRead('/workspaces/a/agents',()=>new Promise(resolve=>{finish=resolve;}));
  assert.equal(await coalesceRead('/workspaces/b/agents',async()=> 'B'),'B');
  const previous=readContextVersion();invalidateReadContext();
  assert.ok(readContextVersion()>previous);
  assert.equal(await coalesceRead('/workspaces/a/agents',async()=> 'new-context'),'new-context');
  finish('old-context');await first;
  assert.equal(await coalesceRead('/workspaces/a/agents',async()=> 'fresh'),'fresh');
});
test('a failed read is not cached or retried',async()=>{
  invalidateReadContext();let calls=0;
  await assert.rejects(coalesceRead('/failure',async()=>{calls++;throw new Error('unavailable');}),/unavailable/);
  assert.equal(calls,1);
  assert.equal(await coalesceRead('/failure',async()=>{calls++;return 'explicit-refresh';}),'explicit-refresh');
  assert.equal(calls,2);
});

test('a completed write can force a new read without invalidating unrelated readers',async()=>{
  invalidateReadContext();let finish;
  const version=readContextVersion();
  const old=coalesceRead('/metadata',()=>new Promise(resolve=>{finish=resolve;}));
  forgetPendingReads();
  assert.equal(readContextVersion(),version);
  assert.equal(await coalesceRead('/metadata',async()=> 'after-write'),'after-write');
  finish('before-write');await old;
  assert.equal(await coalesceRead('/metadata',async()=> 'fresh'),'fresh');
});
