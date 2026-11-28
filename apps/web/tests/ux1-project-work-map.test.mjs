import test from 'node:test';
import assert from 'node:assert/strict';
import {projectProjectWork} from '../src/features/maps/projectWork.ts';

const project=id=>({id,workspace_id:'one',name:`Project ${id}`,status:'active'});
const work={missions:[{id:'same',objective:'Shared Mission',state:'approved'}],tasks:[{id:'same',mission_id:'same',title:'Shared Task',state:'pending'},
  {id:'standalone',mission_id:null,title:'Independent Task',state:'pending'}],next_mission_cursor:null,next_task_cursor:null};

test('Project projection keeps typed canonical nodes and explicit links',()=>{
  const result=projectProjectWork(project('p1'),work);
  assert.deepEqual(result.nodes.map(node=>node.id),['project:p1','mission:same','task:standalone','task:same']);
  assert.deepEqual(result.edges.map(edge=>[edge.source,edge.target,edge.kind]),[
    ['project:p1','mission:same','project_membership'],['project:p1','task:standalone','project_membership'],
    ['project:p1','task:same','project_membership'],['mission:same','task:same','mission_task']]);
  const other=projectProjectWork(project('p2'),work);
  assert.equal(other.nodes.find(node=>node.id==='task:same').id,'task:same');
  assert.notEqual(other.edges[0].source,result.edges[0].source);
  assert.ok(result.nodes.every(node=>node.workspaceId==='one'));
  assert.ok(result.edges.every(edge=>edge.provenance==='recorded'&&edge.referenceId));
});

test('Project projection remains bounded and preserves a selected loaded Task',()=>{
  const many={missions:work.missions,tasks:Array.from({length:30},(_,index)=>({id:String(index).padStart(3,'0'),mission_id:'same',title:`Task ${index}`,state:'pending'})),
    next_mission_cursor:'next',next_task_cursor:'next'};
  const result=projectProjectWork(project('p1'),many,'task:029');
  assert.ok(result.nodes.length<=12);
  assert.ok(result.edges.length<=18);
  assert.ok(result.nodes.some(node=>node.id==='task:029'));
  assert.ok(result.omittedReferences>0);
});
