import test from 'node:test';
import assert from 'node:assert/strict';
import {scopedCollaboration} from '../src/features/maps/collaboration.ts';

test('configured links and recorded requests remain separate and scoped',()=>{
  const workspaceId='workspace-a';
  const agents=[{id:'a',workspace_id:workspaceId},{id:'b',workspace_id:workspaceId},{id:'foreign',workspace_id:'workspace-b'}];
  const relations=[{id:'report',source_id:'a',target_id:'b',kind:'reports_to'},
    {id:'consults',source_id:'a',target_id:'b',kind:'consults'},
    {id:'hidden',source_id:'a',target_id:'foreign',kind:'peers'}];
  const requests=[{id:'actual',from_agent_id:'a',to_agent_id:'b',kind:'consult',state:'queued'},
    {id:'foreign-request',from_agent_id:'a',to_agent_id:'foreign',kind:'delegate',state:'queued'}];
  const result=scopedCollaboration(workspaceId,agents,relations,requests);
  assert.deepEqual(result.configured.map(item=>item.id),['consults']);
  assert.deepEqual(result.recorded.map(item=>item.id),['actual']);
  assert.equal(result.omitted,2);
});
