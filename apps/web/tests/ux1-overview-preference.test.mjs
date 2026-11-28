import test from 'node:test';
import assert from 'node:assert/strict';
import {resolveOverviewLens} from '../src/overviewPreference.ts';

test('six starting points use only their operating model and recorded work for default lens',()=>{
  assert.equal(resolveOverviewLens('',null,'company','autonomous-company',false),'structure');
  assert.equal(resolveOverviewLens('',null,'company','autonomous-company',true),'work');
  assert.equal(resolveOverviewLens('',null,'team','agent-team',true),'structure');
  assert.equal(resolveOverviewLens('',null,'project','software-studio',false),'work');
  assert.equal(resolveOverviewLens('',null,'mission','focused-mission',false),'work');
  assert.equal(resolveOverviewLens('',null,'mission','research-lab',false),'work');
  assert.equal(resolveOverviewLens('',null,'custom','blank',true),'structure');
});

test('explicit query and scoped stored view override defaults without accepting unknown lenses',()=>{
  assert.equal(resolveOverviewLens('?lens=collaboration','work','company','autonomous-company',true),'collaboration');
  assert.equal(resolveOverviewLens('?lens=unknown','work','company','autonomous-company',true),'structure');
  assert.equal(resolveOverviewLens('','collaboration','team','agent-team',false),'collaboration');
  assert.equal(resolveOverviewLens('','invalid','custom','blank',false),'structure');
});
