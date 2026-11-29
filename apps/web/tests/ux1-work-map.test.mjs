import test from 'node:test';
import assert from 'node:assert/strict';
import {projectOverviewWork} from '../src/features/maps/work.ts';

const mission=(id,workspace_id='one')=>({id,workspace_id,objective:`Mission ${id}`,state:'approved'});
const task=(id,mission_id=null)=>({id,mission_id,kind:mission_id?'mission':'standalone',title:`Task ${id}`,state:'pending'});

test('Overview Work projection connects only recorded Mission Task membership',()=>{
  const result=projectOverviewWork('one',[mission('same'),mission('foreign','two')],[task('same','same'),task('orphan','missing'),task('solo')]);
  assert.equal(result.nodes.filter(node=>node.id==='mission:same').length,1);
  assert.equal(result.nodes.filter(node=>node.id==='task:same').length,1);
  assert.deepEqual(result.edges.map(edge=>[edge.source,edge.target,edge.kind]),[['mission:same','task:same','mission_task']]);
  assert.ok(result.omittedReferences>0);
  assert.ok(!result.nodes.some(node=>node.id==='mission:foreign'));
});

test('Overview Work projection caps preview and keeps a selected loaded Task visible',()=>{
  const tasks=Array.from({length:25},(_,index)=>task(String(index).padStart(3,'0'),'m1'));
  const result=projectOverviewWork('one',[mission('m1')],tasks,'task:024');
  assert.equal(result.nodes.length,12);
  assert.ok(result.nodes.some(node=>node.id==='task:024'));
  assert.ok(result.edges.length<=18);
  assert.equal(result.omittedReferences,14);
});

test('Overview Work groups one canonical Task under two recorded Projects',()=>{
  const projects=[{id:'p1',workspace_id:'one',name:'Catalog',status:'active',mission_ids:['m1'],task_ids:['shared']},
    {id:'p2',workspace_id:'one',name:'Storefront',status:'active',mission_ids:[],task_ids:['shared','outside']},
    {id:'foreign',workspace_id:'two',name:'Secret',status:'active',mission_ids:['m1'],task_ids:['shared']}];
  const result=projectOverviewWork('one',[mission('m1')],[task('shared','m1')],'project:p2',projects);
  assert.equal(result.nodes.filter(node=>node.id==='task:shared').length,1);
  assert.deepEqual(result.nodes.filter(node=>node.kind==='project').map(node=>node.id),['project:p2','project:p1']);
  assert.deepEqual(result.edges.filter(edge=>edge.kind==='project_membership').map(edge=>[edge.source,edge.target]),[
    ['project:p2','task:shared'],['project:p1','mission:m1'],['project:p1','task:shared']]);
  assert.ok(result.edges.every(edge=>edge.provenance==='recorded'&&edge.referenceId));
  assert.ok(result.omittedReferences>0);
  assert.ok(!result.nodes.some(node=>node.label==='Secret'));
});
