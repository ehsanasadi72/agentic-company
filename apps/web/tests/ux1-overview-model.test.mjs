import test from 'node:test';
import assert from 'node:assert/strict';
import {overviewActions} from '../src/overviewModel.ts';

const wid='00000000-0000-4000-8000-000000000001';
const mission={id:'00000000-0000-4000-8000-000000000002',workspace_id:wid,objective:'Review catalog plan',state:'proposed',error_code:null};
const task=(id,owner_is_current_user)=>({id,kind:'standalone',mission_id:null,title:`Task ${id}`,state:'pending',owner_is_current_user});

test('unavailable Reviews do not hide a healthy Mission or owned Task',()=>{
  const result=overviewActions(wid,{reviews:null,missions:[mission],missionError:false,tasks:[task('agent',false),task('mine',true)],resources:null});
  assert.deepEqual(result.needsYou.map(item=>item.kind),['mission','task','unavailable']);
  assert.equal(result.focus.path,`/workspaces/${wid}/missions/${mission.id}`);
  assert.equal(result.needsYou[1].path,`/workspaces/${wid}/tasks/mine`);
});

test('reviewed decisions retain priority and Agent-owned Tasks are never mine',()=>{
  const result=overviewActions(wid,{reviews:{items:[{kind:'mission',mission_id:mission.id,task_id:null,title:'Plan review',state:'proposed'}],total:1,offset:0,truncated:false,release_ready:false},missions:[],missionError:false,tasks:[task('agent',false)],resources:null});
  assert.deepEqual(result.needsYou.map(item=>item.kind),['review']);
  assert.equal(result.focus.description,'Plan review');
});

test('next work exposes prerequisites and links known review versions',()=>{
  const blocked={...task('blocked',true),unfinished_prerequisites:1};
  const base={reviews:{items:[],total:0},missions:[],missionError:false,tasks:[blocked],resources:null};
  assert.equal(overviewActions(wid,base).focus.action,'Inspect prerequisites');
  assert.equal(overviewActions(wid,{...base,tasks:[blocked,task('ready',true)]}).focus.action,'Open task');
  const review={kind:'plan',mission_id:mission.id,task_id:null,review_id:mission.id,title:'Review this revision',evidence_sha256:'a'.repeat(64)};
  const result=overviewActions(wid,{...base,reviews:{items:[review],total:1}});
  assert.equal(result.focus.action,'Review plan');
  assert.ok(result.focus.path.endsWith(`?review=plan&revision=${review.evidence_sha256}#plan-${mission.id}`));
});

test('refreshing or forbidden sources cannot rank stale work as a current decision',()=>{
  const result=overviewActions(wid,{reviews:{items:[{kind:'mission',mission_id:mission.id,task_id:null,title:'Old review',state:'proposed'}],total:1},
    reviewLoading:true,reviewForbidden:true,missions:[mission],missionError:false,missionLoading:true,tasks:[task('mine',true)],taskLoading:true,
    taskForbidden:true,resources:null});
  assert.deepEqual(result.needsYou,[]);
  const forbidden=overviewActions(wid,{reviews:null,reviewForbidden:true,missions:[],missionError:false,tasks:null,taskForbidden:true,resources:null});
  assert.deepEqual(forbidden.needsYou,[]);
});

test('empty workspace offers Agent setup and does not invent a running profile',()=>{
  const result=overviewActions(wid,{reviews:{items:[],total:0},missions:[],missionError:false,tasks:[],resources:null,agentCount:0});
  assert.equal(result.focus.action,'Set up an Agent');
  assert.equal(result.focus.path,`/workspaces/${wid}/team`);
  const editor=overviewActions(wid,{reviews:{items:[],total:0},missions:[],missionError:false,tasks:[],resources:null,agentCount:0,canManage:false});
  assert.equal(editor.focus.path,`/workspaces/${wid}/tasks`);
});

test('profile labels alone never imply a missing model, and viewers can follow work',()=>{
  const base={reviews:{items:[],total:0},missions:[],missionError:false,tasks:[],resources:null,agentCount:2,enabledWithModelCount:0};
  assert.equal(overviewActions(wid,{...base,canEdit:true}).focus.action,'View work');
  assert.equal(overviewActions(wid,{...base,canEdit:false}).focus.action,'Open Tasks');
});
