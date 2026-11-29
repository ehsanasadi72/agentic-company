import test from 'node:test';
import assert from 'node:assert/strict';
import {projectTaskDependencies} from '../src/features/maps/tasks.ts';

const wid='00000000-0000-4000-8000-000000000001';
const mid='00000000-0000-4000-8000-000000000002';
const task=(id,prerequisite_ids=[],overrides={})=>({id,workspace_id:wid,mission_id:mid,task_key:id,title:`Task ${id}`,state:'pending',prerequisite_ids,...overrides});

test('Task projection points from every prerequisite to its dependent',()=>{
  const result=projectTaskDependencies(wid,mid,[task('child',['left','right']),task('right'),task('left')]);
  assert.deepEqual(result.edges.map(edge=>[edge.source,edge.target]),[['task:left','task:child'],['task:right','task:child']]);
});

test('Task projection rejects missing prerequisites, cycles and duplicate task ids',()=>{
  assert.equal(projectTaskDependencies(wid,mid,[task('a',['missing'])]),null);
  assert.equal(projectTaskDependencies(wid,mid,[task('a',['b']),task('b',['a'])]),null);
  assert.equal(projectTaskDependencies(wid,mid,[task('a'),task('a')]),null);
});

test('foreign workspace Tasks cannot appear as nodes or satisfy prerequisites',()=>{
  const foreign=task('foreign',[],{workspace_id:'00000000-0000-4000-8000-000000000003'});
  assert.equal(projectTaskDependencies(wid,mid,[task('child',['foreign']),foreign]),null);
  const isolated=projectTaskDependencies(wid,mid,[task('local'),foreign]);
  assert.deepEqual(isolated.nodes.map(node=>node.id),['task:local']);
  assert.equal(isolated.omittedReferences,1);
});

test('Task graph limits only records in the selected Mission',()=>{
  const foreign=Array.from({length:100},(_,index)=>task(`foreign-${index}`,[],{mission_id:'00000000-0000-4000-8000-000000000004'}));
  assert.equal(projectTaskDependencies(wid,mid,[task('local'),...foreign]).nodes.length,1);
  assert.equal(projectTaskDependencies(wid,mid,Array.from({length:81},(_,index)=>task(`local-${index}`))),null);
});
