import test from 'node:test';
import assert from 'node:assert/strict';
import {layoutMap} from '../src/features/maps/layout.ts';

const node=(id,kind='agent')=>({id,kind,label:id,detail:`Detail ${id}`});
const edge=(id,source,target,kind='reports_to')=>({id,source,target,kind,label:id});

const cases=[
  {name:'organization',nodes:[node('team:a','team'),node('agent:a'),node('agent:b')],edges:[edge('member:1','team:a','agent:a','membership'),edge('member:2','team:a','agent:b','membership')]},
  {name:'reporting cycle',nodes:[node('agent:a'),node('agent:b'),node('agent:c')],edges:[edge('r1','agent:a','agent:b'),edge('r2','agent:b','agent:c'),edge('r3','agent:c','agent:a')]},
  {name:'task dependency',nodes:[node('task:a','task'),node('task:b','task'),node('task:c','task')],edges:[edge('p1','task:a','task:c','prerequisite'),edge('p2','task:b','task:c','prerequisite')]},
  {name:'project membership',nodes:[node('project:a','project'),node('mission:a','mission'),node('task:a','task')],edges:[edge('m1','project:a','mission:a','project_membership'),edge('m2','project:a','task:a','project_membership')]},
  {name:'empty graph',nodes:[],edges:[]},
];

for(const projection of cases){
  test(`${projection.name} layout stays finite and deterministic with shuffled input`,()=>{
    for(const direction of ['TB','LR']){
      const baseline=layoutMap({...projection,omittedReferences:0},direction);
      const shuffled=layoutMap({nodes:[...projection.nodes].reverse(),edges:[...projection.edges].reverse(),omittedReferences:0},direction);
      assert.deepEqual(shuffled,baseline);
      assert.equal(baseline.nodes.length,projection.nodes.length);
      for(const item of baseline.nodes){assert.ok(Number.isFinite(item.x));assert.ok(Number.isFinite(item.y));}
    }
  });
}

test('layout drops dangling edges rather than drawing an untrusted endpoint',()=>{
  const result=layoutMap({nodes:[node('agent:a')],edges:[edge('missing','agent:a','agent:absent')],omittedReferences:1},'TB');
  assert.deepEqual(result.edges,[]);
  assert.equal(result.nodes.length,1);
});
