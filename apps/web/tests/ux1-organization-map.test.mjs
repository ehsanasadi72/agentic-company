import test from 'node:test';
import assert from 'node:assert/strict';
import {projectOrganization} from '../src/features/maps/organization.ts';
import {fixtureOrganization} from './fixtures/ux1-starter.mjs';

const agent=(id,workspace_id='one')=>({id,workspace_id,name:id,role:'Tester',enabled:true,capabilities:[],skills:[],model_profile:null,version:1});
const team=(id,member_ids,workspace_id='one')=>({id,workspace_id,name:id,member_ids});
const relation=(id,source_id,target_id,kind)=>({id,source_id,target_id,kind});

test('organization projection uses typed ids and preserves multi-team membership',()=>{
  const result=projectOrganization('one',[agent('same'),agent('b')],[team('same',['same','b']),team('other',['same'])],[]);
  assert.deepEqual(result.nodes.map(node=>node.id),['team:same','team:other','agent:same','agent:b']);
  assert.deepEqual(result.edges.map(edge=>edge.id),['member:same:same','member:same:b','member:other:same']);
  assert.ok(result.nodes.every(node=>node.workspaceId==='one'));
  assert.ok(result.edges.every(edge=>edge.provenance==='configured'&&edge.referenceId));
});

test('starter fixture has recorded membership and collaboration but no run state',()=>{
  const {workspaceId,agents,teams,relations}=fixtureOrganization;
  const result=projectOrganization(workspaceId,agents,teams,relations);
  assert.equal(result.nodes.length,3);
  assert.deepEqual(result.edges.map(edge=>edge.kind),['membership','membership','consults']);
  assert.ok(result.nodes.every(node=>!('running' in node)));
});

test('foreign and missing references never create graph edges',()=>{
  const result=projectOrganization('one',[agent('a'),agent('foreign','two')],[team('t',['a','foreign','missing']),team('ft',['a'],'two')],
    [relation('good','a','a','peers'),relation('bad','a','foreign','consults')]);
  assert.deepEqual(result.edges.map(edge=>edge.id),['member:t:a','relation:good']);
  assert.equal(result.omittedReferences,3);
});

test('recorded relation direction and kind survive cycles without inventing hierarchy',()=>{
  const result=projectOrganization('one',[agent('a'),agent('b')],[],[
    relation('ab','a','b','reports_to'),relation('ba','b','a','reports_to'),relation('peer','a','b','peers')]);
  assert.deepEqual(result.edges.map(edge=>[edge.source,edge.target,edge.kind]),[
    ['agent:a','agent:b','reports_to'],['agent:b','agent:a','reports_to'],['agent:a','agent:b','peers']]);
});
