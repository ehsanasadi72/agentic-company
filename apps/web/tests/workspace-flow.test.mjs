import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript';

function loadTypeScript(file, dependencies={}) {
  const source = readFileSync(new URL('../src/' + file, import.meta.url), 'utf8');
  const output = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  if(file==='api.ts'&&!dependencies['./pendingReads'])dependencies['./pendingReads']=loadTypeScript('pendingReads.ts');
  const module = { exports: {} };
  new Function('exports', 'module', 'require', output)(module.exports, module, name=>{if(!(name in dependencies))throw new Error('Unexpected import '+name);return dependencies[name];});
  return module.exports;
}
const { parseRoute, workspacePath, manualTaskPath, newManualTaskPath, newConversationPath, newAgentConversationPath, projectPath, goalPath, agentPath, taskAssistantPath, workspaceAssistantPath } = loadTypeScript('routes.ts');
const { missionStatus, ACTIVE_MISSIONS, repairProgressSummary, repairTaskState } = loadTypeScript('missionStatus.ts');
const { conversationTurnStatus } = loadTypeScript('conversationTurnStatus.ts');
const { relationshipGroups, relationshipLabel } = loadTypeScript('relationshipMap.ts');
const { taskGraphLayers } = loadTypeScript('taskGraphLayers.ts');
const workBoard = loadTypeScript('workBoard.ts');
const { workCardState } = workBoard;
const { parseTaskDraft, parseTaskDrafts, taskDraftInstructions, assistantDraftInstructions, visibleTaskRequest } = loadTypeScript('taskDraft.ts');
const wid = '12345678-1234-1234-1234-123456789abc';
const mid = '87654321-4321-4321-4321-cba987654321';

test('repair progress keeps a task blocker and independent QA outcomes distinct', () => {
  const progress = {
    tasks: [{state: 'pending', readiness: 'ready'}],
    next_step: {code: 'missing_capability', required_capabilities: ['coding']},
    qa: null,
    execution_state: null,
  };
  assert.deepEqual(repairProgressSummary(progress), {
    headline: 'Repair task needs a coding agent', qa: 'QA not requested', execution: 'No execution recorded',
  });
  assert.equal(repairTaskState(progress.tasks[0]), 'Ready to start');
  assert.equal(repairTaskState({state: 'reviewed', readiness: 'earlier_plan'}), 'Earlier plan');
  assert.equal(repairProgressSummary({...progress, qa: {
    state: 'functional_qa_ready_for_independent_review', verdict: null,
  }}).qa, 'QA awaiting independent review');
  assert.equal(repairProgressSummary({...progress, qa: {
    state: 'rework_required', verdict: 'changes_required',
  }}).qa, 'QA requested changes');
  assert.equal(repairProgressSummary({...progress, qa: {
    state: 'review_accepted', verdict: 'accepted',
  }}).qa, 'QA accepted');
});

test('the board preserves the distinction between starting, review, and recorded outcomes', () => {
  assert.deepEqual(workCardState('active'), {column:'progress',label:'Task started'});
  assert.deepEqual(workCardState('review_ready'), {column:'review',label:'Advice needs review'});
  assert.deepEqual(workCardState('human_reported_done'), {column:'outcomes',label:'Completion reported'});
  assert.deepEqual(workCardState('reviewed'), {column:'outcomes',label:'Advice reviewed'});
  assert.deepEqual(workCardState('pending', 1), {column:'attention',label:'Waiting for prerequisites'});
  assert.deepEqual(workCardState('pending', 0), {column:'todo',label:'Pending'});
  assert.equal(workCardState('future_state').column, 'attention');
});

test('Work keeps ownership blockers and independent QA distinct across statuses', () => {
  const {workItemStatus} = workBoard;
  const entry = {state:'pending', unfinished_prerequisites:1,
    owner_issue:{code:'missing_capability',required_capabilities:['coding']}};
  assert.deepEqual(workItemStatus(entry), {column:'attention',label:'Needs coding agent'});
  const active = {state:'active',functional_qa:{state:'functional_qa_ready_for_independent_review'}};
  assert.deepEqual(workItemStatus(active), {column:'review',label:'Task started',qaLabel:'QA awaiting independent review'});
  assert.deepEqual(workItemStatus({...active,functional_qa:{state:'review_accepted'}}),
    {column:'progress',label:'Task started',qaLabel:'QA accepted'});
  assert.equal(workItemStatus({...active,functional_qa:{state:'rework_required'}}).column, 'attention');
});

test('a functional QA decision opens the precise job, signed receipt and candidate source', () => {
  const routes = loadTypeScript('routes.ts');
  const {reviewPath} = loadTypeScript('reviewLinks.ts', {'./routes.ts':routes});
  const target = new URL(reviewPath(wid,{kind:'functional_qa',mission_id:mid,task_id:wid,
    review_id:'qa-job',receipt_id:'signed',evidence_sha256:'revision',qa_version:4}), 'http://localhost');
  assert.equal(target.hash,'#task-qa-'+wid);
  assert.deepEqual(Object.fromEntries(target.searchParams), {review:'functional_qa',job:'qa-job',receipt:'signed',
    revision:'revision',version:'4'});
});

test('task assistant routes stay private and resolve only well-formed IDs', () => {
  assert.deepEqual(parseRoute(taskAssistantPath(wid)), {screen:'workspace',workspaceId:wid,tab:'conversations',taskAssistant:true,newConversation:true});
  assert.deepEqual(parseRoute(taskAssistantPath(wid,mid)), {screen:'workspace',workspaceId:wid,tab:'conversations',taskAssistant:true,conversationId:mid});
  assert.deepEqual(parseRoute(taskAssistantPath(wid,'invalid')), {screen:'not-found'});
});

test('workspace assistant entry and private thread routes preserve their workspace', () => {
  assert.deepEqual(parseRoute(workspaceAssistantPath(wid)), {screen:'workspace',workspaceId:wid,tab:'assistant',newConversation:true});
  assert.deepEqual(parseRoute(workspaceAssistantPath(wid,mid)), {screen:'workspace',workspaceId:wid,tab:'assistant',conversationId:mid});
  assert.deepEqual(parseRoute(workspaceAssistantPath(wid,'invalid')), {screen:'not-found'});
});

test('one valid task proposal is editable data and plain responses keep their original text', () => {
  const result = {title:'Review checkout',expected_result:'A reviewed checkout test is recorded'};
  const block = data => '```task-draft\n' + JSON.stringify(data) + '\n```';
  assert.deepEqual(parseTaskDraft('Proposed task:\n' + block(result)), result);
  assert.equal(parseTaskDraft('Which site should I use?'), null);
  assert.equal(parseTaskDraft(block({...result, tool:'publish'})), null);
  assert.equal(parseTaskDraft(block({...result, title:'Any\u0000title'})), null);
  assert.equal(parseTaskDraft(block(result) + '\n' + block(result)), null);
  assert.equal(visibleTaskRequest('My work' + taskDraftInstructions), 'My work');
  assert.equal(visibleTaskRequest('Original text'), 'Original text');
});

test('Assistant supports up to five distinct valid task proposals and hides only its exact prompt suffix', () => {
  const drafts = Array.from({length:6},(_,i)=>({title:`Task ${i+1}`,expected_result:`Verify outcome ${i+1}`}));
  const render = data => data.map(draft=>'\x60\x60\x60task-draft\n'+JSON.stringify(draft)+'\n\x60\x60\x60').join('\n');
  assert.deepEqual(parseTaskDrafts(render(drafts.slice(0,5))), drafts.slice(0,5));
  assert.deepEqual(parseTaskDrafts(render(drafts)), []);
  assert.deepEqual(parseTaskDrafts(render([drafts[0],drafts[0]])), []);
  assert.deepEqual(parseTaskDrafts(render([drafts[0],{...drafts[1],owner:'invalid'}])), []);
  assert.equal(visibleTaskRequest('Prepare work'+assistantDraftInstructions), 'Prepare work');
});

test('organization reporting stays separate from collaboration paths and Task dependencies', () => {
  const relations = [
    {id:'r1',source_id:'a',target_id:'b',kind:'reports_to'},
    {id:'r2',source_id:'a',target_id:'c',kind:'consults'},
    {id:'r3',source_id:'b',target_id:'c',kind:'peers'},
  ];
  const groups = relationshipGroups(relations);
  assert.deepEqual(groups.reporting.map(item => item.id),['r1']);
  assert.deepEqual(groups.collaboration.map(item => item.id),['r2','r3']);
  assert.equal(relationshipLabel.peers,'peers with');
});

test('Task map keeps parallel prerequisites and rejects missing or cyclic edges', () => {
  const rootA={id:'a',task_key:'a',prerequisite_ids:[]};
  const rootB={id:'b',task_key:'b',prerequisite_ids:[]};
  const child={id:'c',task_key:'c',prerequisite_ids:['a','b']};
  const last={id:'d',task_key:'d',prerequisite_ids:['c']};
  assert.deepEqual(taskGraphLayers([last,child,rootB,rootA]).map(layer=>layer.map(task=>task.id)),[['a','b'],['c'],['d']]);
  assert.equal(taskGraphLayers([rootA,{...child,prerequisite_ids:['missing']}]),null);
  assert.equal(taskGraphLayers([{...rootA,prerequisite_ids:['c']},child]),null);
});

test('conversation statuses explain blocked, queued, unknown and completed outcomes', () => {
  assert.match(conversationTurnStatus('blocked',false),/blocked/);
  assert.match(conversationTurnStatus('queued',false),/queued/);
  assert.match(conversationTurnStatus('unknown',false),/Outcome unknown\. Check the run/);
  assert.equal(conversationTurnStatus('completed',true),'Response complete.');
  assert.match(conversationTurnStatus('completed',false),/response is unavailable/);
});

test('saved mission URLs retain workspace, view and mission identity', () => {
  assert.deepEqual(parseRoute(workspacePath(wid, 'missions', mid)), { screen: 'workspace', workspaceId: wid, tab: 'missions', missionId: mid });
  assert.deepEqual(parseRoute(`/workspaces/${wid}`), { screen: 'workspace', workspaceId: wid, tab: 'overview', missionId: undefined });
  assert.equal(parseRoute(`/workspaces/${wid}/team/`).tab, 'team');
});
test('Agent profile URL retains Workspace scope and rejects malformed nesting', () => {
  assert.deepEqual(parseRoute(agentPath(wid, mid)), {screen:'workspace',workspaceId:wid,tab:'team',agentId:mid});
  assert.deepEqual(parseRoute(agentPath(wid, 'not-an-id')), {screen:'not-found'});
  assert.deepEqual(parseRoute(agentPath(wid, mid) + '/extra'), {screen:'not-found'});
});
test('standalone task list has its own workspace-scoped route', () => {
  assert.deepEqual(parseRoute(workspacePath(wid, 'tasks')), {screen:'workspace', workspaceId:wid, tab:'tasks', missionId:undefined});
  assert.deepEqual(parseRoute(newManualTaskPath(wid)), {screen:'workspace',workspaceId:wid,tab:'tasks',newTask:true});
  assert.deepEqual(parseRoute(manualTaskPath(wid,mid)), {screen:'workspace',workspaceId:wid,tab:'tasks',taskId:mid});
  assert.deepEqual(parseRoute(`/workspaces/${wid}/tasks/not-a-uuid`), {screen:'not-found'});
  assert.deepEqual(parseRoute(newManualTaskPath(wid)+'/extra'), {screen:'not-found'});
  assert.deepEqual(parseRoute(manualTaskPath(wid,mid)+'/extra'), {screen:'not-found'});
});
test('optional Project detail retains Workspace scope and rejects misplaced IDs', () => {
  assert.deepEqual(parseRoute(workspacePath(wid,'projects')),
    {screen:'workspace',workspaceId:wid,tab:'projects',missionId:undefined});
  assert.deepEqual(parseRoute(projectPath(wid,mid)),
    {screen:'workspace',workspaceId:wid,tab:'projects',projectId:mid});
  assert.deepEqual(parseRoute(projectPath(wid,mid)+'/work'),{screen:'not-found'});
  assert.deepEqual(parseRoute(`/workspaces/${wid}/projects/invalid`),{screen:'not-found'});
});
test('Goal detail retains Workspace scope and rejects nested or malformed IDs', () => {
  assert.deepEqual(parseRoute(workspacePath(wid,'goals')),
    {screen:'workspace',workspaceId:wid,tab:'goals',missionId:undefined});
  assert.deepEqual(parseRoute(goalPath(wid,mid)),
    {screen:'workspace',workspaceId:wid,tab:'goals',goalId:mid});
  assert.deepEqual(parseRoute(goalPath(wid,mid)+'/observations'),{screen:'not-found'});
  assert.deepEqual(parseRoute(`/workspaces/${wid}/goals/invalid`),{screen:'not-found'});
});
test('work inbox sends scoped filters and cursor in one read-only request', async () => {
  const oldFetch=globalThis.fetch;let requested='',method;
  globalThis.fetch=async (url,init)=>{requested=String(url);method=init?.method;
    return {ok:true,status:200,json:async()=>({items:[],next_cursor:null})};};
  try {
    const module=loadTypeScript('api.ts',{'./accessState':loadTypeScript('accessState.ts')});
    assert.deepEqual(await module.api.workInbox(wid,mid,{kind:'mission',owner:'mine'}),{items:[],next_cursor:null});
    const url=new URL(requested,'http://local.test');
    assert.equal(url.pathname,`/api/workspaces/${wid}/work-inbox`);
    assert.equal(url.searchParams.get('after'),mid);
    assert.equal(url.searchParams.get('kind'),'mission');
    assert.equal(url.searchParams.get('owner'),'mine');
    assert.ok(!method || method==='GET');
  } finally {globalThis.fetch=oldFetch;}
});
test('private conversations have a workspace route and reject unexpected nested IDs', () => {
  assert.deepEqual(parseRoute(workspacePath(wid, 'conversations')), {screen:'workspace', workspaceId:wid, tab:'conversations', missionId:undefined});
  assert.deepEqual(parseRoute(newAgentConversationPath(wid,mid)), {screen:'workspace',workspaceId:wid,tab:'conversations',newConversationAgentId:mid});
  assert.deepEqual(parseRoute(newConversationPath(wid)), {screen:'workspace',workspaceId:wid,tab:'conversations',newConversation:true});
  assert.deepEqual(parseRoute(`/workspaces/${wid}/conversations/new/invalid`), {screen:'not-found'});
  assert.deepEqual(parseRoute(newAgentConversationPath(wid,mid)+'/extra'), {screen:'not-found'});
  assert.deepEqual(parseRoute(`/workspaces/${wid}/conversations/${mid}`), {screen:'workspace',workspaceId:wid,tab:'conversations',conversationId:mid});
  assert.deepEqual(parseRoute(`/workspaces/${wid}/conversations/invalid`), {screen:'not-found'});
});
test('knowledge URLs pin valid revisions without changing other workspace routes', () => {
  assert.deepEqual(parseRoute(workspacePath(wid, 'knowledge')), {screen:'workspace', workspaceId:wid, tab:'knowledge', missionId:undefined});
  const path = `/workspaces/${wid}/knowledge/${mid}`;
  assert.deepEqual(parseRoute(path), {screen:'workspace', workspaceId:wid, tab:'knowledge', sourceId:mid});
  assert.equal(parseRoute(path + '/2').sourceRevision, 2);
  assert.deepEqual(parseRoute(path + '/0'), {screen:'not-found'});
  const configuration = parseRoute(agentPath(wid, mid) + '/configuration');
  assert.equal(configuration.agentId, mid);
  assert.equal(configuration.agentView, 'configuration');
});
test('creation is one explicit location and is distinct from persisted mission details', () => {
  assert.equal(parseRoute(`/workspaces/${wid}/missions/new`).missionId, 'new');
  assert.deepEqual(parseRoute('/workspaces/new'), { screen: 'create' });
});
test('invalid and cross-view detail URLs are not silently treated as the overview', () => {
  for (const path of ['/unknown', '/workspaces/not-an-id', `/workspaces/${wid}/settings/${mid}`, `/workspaces/${wid}/missions/${mid}/unexpected`, '/workspaces/%2Fetc/overview']) {
    assert.deepEqual(parseRoute(path), { screen: 'not-found' }, path);
  }
});
test('missing model explains recovery without claiming that the goal was lost', () => {
  const result = missionStatus({state:'blocked',error_code:'MODEL_NOT_CONFIGURED'});
  assert.equal(result.label, 'Needs model setup');
  assert.match(result.next, /goal is saved/);
  assert.match(result.next, /administrator/);
});
test('reviewed evidence never becomes release approval or automatic delivery', () => {
  const result = missionStatus({state:'reviewed',error_code:null});
  assert.equal(result.label, 'Evidence reviewed');
  assert.match(result.next, /not a merge or release approval/);
  assert.equal(ACTIVE_MISSIONS.has('reviewed'), false);
  assert.equal(ACTIVE_MISSIONS.has('execution_queued'), true);
});
test('unknown recorded states are explained rather than promoted to success', () => {
  assert.equal(missionStatus({state:'unexpected',error_code:null}).label, 'Unknown status');
  assert.equal(missionStatus({state:'planning',error_code:'MODEL_NOT_CONFIGURED'}).label, 'Planning');
});
test('a failed plan revision preserves review state instead of presenting approval', () => {
  const status=missionStatus({state:'revision_failed',error_code:'PLANNING_FAILED'});
  assert.equal(status.label,'Plan revision failed');
  assert.match(status.next,/earlier proposal is preserved/);
  assert.equal(ACTIVE_MISSIONS.has('revision_failed'),false);
});

const { taskPath } = loadTypeScript('routes.ts');
const { taskStatus } = loadTypeScript('taskStatus.ts', {'./workBoard': workBoard});
const { codeReadiness } = loadTypeScript('codeReadiness.ts');
const tid = '99999999-1234-1234-1234-123456789abc';
const pending = {state:'pending', readiness:'owner_required', owner_agent_id:null,
  waiting_for_ids:[], waiting_for_delegated_child_ids:[], attempts:0, attempt_limit:3};
const owner = {id:'owner',enabled:true};

test('Task details retain all three scoped IDs and reject incomplete or misplaced routes', () => {
  assert.deepEqual(parseRoute(taskPath(wid,mid,tid)), {screen:'workspace',workspaceId:wid,tab:'missions',missionId:mid,taskId:tid});
  for (const path of [`/workspaces/${wid}/missions/new/tasks/${tid}`, `/workspaces/${wid}/missions/${mid}/tasks`,
      `/workspaces/${wid}/missions/${mid}/tasks/not-an-id`, `/workspaces/${wid}/team/${mid}/tasks/${tid}`,
      taskPath(wid,mid,tid)+'/extra']) assert.equal(parseRoute(path).screen,'not-found');
});
test('prerequisites and delegated review are explained before a start is suggested', () => {
  assert.equal(taskStatus({...pending,waiting_for_ids:['prior']},[]).label,'Waiting for prerequisites');
  assert.equal(taskStatus({...pending,state:'review_ready',waiting_for_delegated_child_ids:['child']},[]).label,'Waiting for delegated review');
  assert.equal(taskStatus({...pending,state:'reviewed',waiting_for_delegated_child_ids:['changed-child']},[]).label,'Waiting for delegated review');
});
test('owner requirement is distinct from unavailable or disabled profiles', () => {
  assert.equal(taskStatus(pending,[]).label,'Choose an owner');
  const assigned = {...pending,owner_agent_id:'owner',readiness:'ready_to_start'};
  assert.equal(taskStatus(assigned,[]).label,'Owner unavailable');
  assert.equal(taskStatus(assigned,[{...owner,enabled:false}]).label,'Owner unavailable');
  assert.equal(taskStatus(assigned,[owner]).label,'Ready for a bounded start');
  assert.match(taskStatus(assigned,[owner]).next,/not been checked/);
});
test('rework budgets and advisory review do not promise completed code or release', () => {
  assert.equal(taskStatus({...pending,state:'needs_changes',attempts:3},[]).label,'Attempt limit reached');
  assert.equal(taskStatus({...pending,state:'needs_changes',attempts:2},[]).label,'Rework requested');
  assert.match(taskStatus({...pending,state:'reviewed'},[]).next,/not code QA/);
  assert.equal(taskStatus({...pending,state:'unknown'},[]).label,'Status needs inspection');
});
test('an active Task or queued consultation is not presented as an executed answer', () => {
  assert.match(taskStatus({...pending,state:'active'},[]).next,/does not mean an Agent has executed/);
  assert.equal(taskStatus({...pending,state:'active',consultation_state:'waiting'},[]).label,'Consultation pending');
  assert.equal(taskStatus({...pending,state:'active',consultation_state:'blocked'},[]).label,'Consultation needs attention');
});
test('Git prerequisites distinguish no checkout, queued work, and actual preparation failures', () => {
  assert.equal(codeReadiness([],[]).label,'Prepare a checkout for code work');
  assert.match(codeReadiness([],[]).next,/Advisory work can continue/);
  assert.equal(codeReadiness([{state:'queued'}],[]).label,'Checkout preparation pending');
  assert.equal(codeReadiness([{state:'failed'}],[]).label,'Checkout needs attention');
  assert.equal(codeReadiness([{state:'ready'}],[]).label,'Create an isolated worktree');
  assert.equal(codeReadiness([{state:'ready'}],[{state:'running'}]).label,'Worktree preparation pending');
  assert.equal(codeReadiness([{state:'ready'}],[{state:'failed'}]).label,'Worktree needs attention');
});
test('a ready worktree is usable despite another failed job but is not execution or model readiness', () => {
  const result = codeReadiness([{state:'failed'},{state:'ready'}],[{state:'failed'},{state:'ready'}]);
  assert.equal(result.label,'Git worktree available');
  assert.match(result.next,/not verified/);
});

const {lineDiff}=loadTypeScript('lineDiff.ts');
const {setAccess,clearAccess,permitsRequest,routeMatches}=loadTypeScript('accessState.ts');
test('capability checks match a whole registered route and fail closed on missing or expired state',()=>{
  const path=`/api/workspaces/${wid}/missions/${mid}/approve`;
  assert.equal(permitsRequest('POST',path),false);
  setAccess(wid,{operations:[{method:'POST',route:'/api/workspaces/{workspace_id}/missions/{mission_id}/approve'}]});
  assert.equal(permitsRequest('POST',path),true);assert.equal(permitsRequest('PUT',path),false);
  assert.equal(permitsRequest('POST',path+'/extra'),false);assert.equal(permitsRequest('POST',path.replace(wid,tid)),false);
  assert.equal(routeMatches('/api/workspaces/{wid}/missions','/api/workspaces//missions'),false);
  clearAccess();assert.equal(permitsRequest('POST',path),false);
});
test('private artifact uploads match the route and send the original query', async () => {
  const access = loadTypeScript('accessState.ts');
  const path = `/api/workspaces/${wid}/artifacts`;
  const filename = 'storefront #1?.png';
  const query = `?request_id=${tid}&filename=${encodeURIComponent(filename)}&visibility=private&confirm_workspace_visibility=false`;
  const file = new File(['image fixture'], filename, {type: 'image/png'});
  access.setAccess(wid, {operations: [{method: 'POST', route: '/api/workspaces/{workspace_id}/artifacts'}]});
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({url, method: init.method, body: init.body});
    return {ok: true, status: 201, json: async () => ({artifact_id: tid})};
  };
  try {
    const {api} = loadTypeScript('api.ts', {'./accessState': access});
    assert.deepEqual(await api.uploadArtifact(wid, file, 'image/png', tid, 'private'), {artifact_id: tid});
    assert.deepEqual(calls, [{url: path + query, method: 'POST', body: file}]);
    assert.equal(access.permitsRequest('PUT', path + query), false);
    assert.equal(access.permitsRequest('POST', path + '/extra' + query), false);
    await assert.rejects(api.uploadArtifact(mid, file, 'image/png', tid, 'private'), {status: 403});
    assert.equal(calls.length, 1);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
test('diff preserves exact before and after lines including final-newline and CRLF changes',()=>{
  for(const [before,after] of [['a\nb\nc\n','a\nB\nc\n'],['','new\n'],['last\n','last'],['a\r\n','a\n'],['<script>','<img>'],['same','same']]){
    const {lines}=lineDiff(before,after);
    assert.equal(lines.filter(l=>l.kind!=='add').map(l=>l.text).join('\n'),before);
    assert.equal(lines.filter(l=>l.kind!=='remove').map(l=>l.text).join('\n'),after);
  }
});
test('large-file diff has a bounded algorithm and explicitly marks grouped replacement',()=>{
  const before=Array.from({length:1600},(_,i)=>'before '+i).join('\n'),after=before.replace('before 800','after 800');
  const result=lineDiff(before,after);assert.equal(result.grouped,true);
  assert.equal(result.lines.filter(l=>l.kind!=='remove').map(l=>l.text).join('\n'),after);
});

test('expired sessions pause old reads and writes until explicit same-session resume',async()=>{
  const oldFetch=globalThis.fetch,oldWindow=globalThis.window;let calls=0,events=0;
  globalThis.window={dispatchEvent:()=>{events++;}};
  globalThis.fetch=async()=>{calls++;return{ok:false,status:401,json:async()=>({detail:'expired'})};};
  try{
    const module=loadTypeScript('api.ts',{'./accessState':loadTypeScript('accessState.ts')});
    await assert.rejects(module.api.missions(wid),e=>e.status===401);
    await assert.rejects(module.api.missions(wid),e=>e.status===401);
    assert.equal(calls,1);assert.equal(events,1);
    globalThis.fetch=async()=>{calls++;return{ok:true,status:200,json:async()=>({authenticated:true})};};
    await module.api.authSession();assert.equal(calls,2);
    await assert.rejects(module.api.missions(wid),e=>e.status===401);assert.equal(calls,2);
    module.setCSRFToken('fresh');await module.api.missions(wid);assert.equal(calls,3);
  }finally{globalThis.fetch=oldFetch;globalThis.window=oldWindow;}
});
test('connection loss retains an explicit unknown-outcome message without retrying a write',async()=>{
  const oldFetch=globalThis.fetch;let calls=0;globalThis.fetch=async()=>{calls++;throw new Error('offline');};
  try{const module=loadTypeScript('api.ts',{'./accessState':loadTypeScript('accessState.ts')});
    await assert.rejects(module.api.createWorkspace({name:'Example',blueprint_id:'focused-mission'}),e=>e.status===0&&/outcome may be unknown/.test(e.message));
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;}
});

test('knowledge search encodes the query and returns revision references',async()=>{
  const oldFetch=globalThis.fetch;let requested='';
  const result={items:[{source_id:'fixture',source_title:'Synthetic',revision:2,quote:'SKU-42',snippet:'SKU-42',start:0,end:6,content_sha256:'fixture'}]};
  globalThis.fetch=async url=>{requested=String(url);return{ok:true,status:200,json:async()=>result};};
  try {
    const module=loadTypeScript('api.ts',{'./accessState':loadTypeScript('accessState.ts')});
    assert.deepEqual(await module.api.searchKnowledge(wid,'Café & SKU-42'),result);
    assert.ok(requested.includes('q='+encodeURIComponent('Café & SKU-42')));
  } finally {globalThis.fetch=oldFetch;}
});
test('plan revision sends the exact source hash and one idempotent request',async()=>{
  const oldFetch=globalThis.fetch;let calls=0,body;
  const access=loadTypeScript('accessState.ts');
  access.setAccess(wid,{operations:[{method:'POST',route:'/api/workspaces/{workspace_id}/missions/{mission_id}/plan/revisions'}]});
  globalThis.fetch=async (url,init)=>{calls++;assert.ok(String(url).endsWith('/missions/'+mid+'/plan/revisions'));
    assert.equal(init.method,'POST');body=JSON.parse(init.body);return{ok:true,status:202,json:async()=>({state:'queued'})};};
  try{
    const module=loadTypeScript('api.ts',{'./accessState':access});
    assert.equal((await module.api.revisePlan(wid,mid,{request_id:tid,source_plan_sha256:'a'.repeat(64)})).state,'queued');
    assert.deepEqual(body,{request_id:tid,source_plan_sha256:'a'.repeat(64)});
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;access.clearAccess();}
});

test('paid plan revision sends the quoted model and saved answer digest', async () => {
  const originalFetch = globalThis.fetch;
  const access = loadTypeScript('accessState.ts');
  const revisionUrl = '/api/workspaces/' + wid + '/missions/' + mid + '/plan/revisions';
  const price = {agent_id: tid, project_id: null, capacity_revision_id: tid, price_revision_id: tid,
    currency: 'codex_credit', maximum_reservation: 1400000, output_tokens: 1024};
  const quote = {...price, source_plan_sha256: 'a'.repeat(64), clarifications_sha256: 'b'.repeat(64), answer_versions: [2]};
  const calls = [];
  access.setAccess(wid, {operations: [{method: 'POST', route: '/api/workspaces/{workspace_id}/missions/{mission_id}/plan/revisions'}]});
  globalThis.fetch = async (url, init) => {
    calls.push(String(url));
    if (calls.length === 1) return {ok: true, status: 200, json: async () => quote};
    assert.deepEqual(JSON.parse(init.body), {request_id: tid, source_plan_sha256: quote.source_plan_sha256,
      clarifications_sha256: quote.clarifications_sha256, model: price});
    return {ok: true, status: 202, json: async () => ({state: 'queued'})};
  };
  try {
    const {api} = loadTypeScript('api.ts', {'./accessState': access});
    assert.deepEqual(await api.planRevisionQuote(wid, mid, tid), quote);
    await api.revisePlan(wid, mid, {request_id: tid, source_plan_sha256: quote.source_plan_sha256,
      clarifications_sha256: quote.clarifications_sha256, model: price});
    assert.deepEqual(calls, [revisionUrl + '/readiness?agent_id=' + tid, revisionUrl]);
  } finally { globalThis.fetch = originalFetch; access.clearAccess(); }
});

test('parent consultation sends only the selected reviewed return within its Task scope',async()=>{
  const oldFetch=globalThis.fetch;let calls=0,body;
  const access=loadTypeScript('accessState.ts');
  access.setAccess(wid,{operations:[{method:'POST',route:'/api/workspaces/{workspace_id}/missions/{mission_id}/tasks/{task_id}/consult'}]});
  globalThis.fetch=async (url,init)=>{calls++;
    assert.ok(String(url).endsWith(`/workspaces/${wid}/missions/${mid}/tasks/${tid}/consult`));
    assert.equal(init.method,'POST');body=JSON.parse(init.body);
    return{ok:true,status:202,json:async()=>({collaboration_id:mid,state:'waiting'})};};
  try{
    const module=loadTypeScript('api.ts',{'./accessState':access});
    await module.api.taskConsult(wid,mid,tid,{expected_version:4,request_key:'task-'+tid,
      to_agent_id:mid,purpose:'Review child result',expected_result:'Advice for parent',
      delegation_return_id:tid});
    assert.deepEqual(body,{expected_version:4,request_key:'task-'+tid,
      to_agent_id:mid,purpose:'Review child result',expected_result:'Advice for parent',
      delegation_return_id:tid});
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;access.clearAccess();}
});

test('citation verification sends only the pinned locator and quote once',async()=>{
  const oldFetch=globalThis.fetch;let calls=0,body;
  const access=loadTypeScript('accessState.ts');
  access.setAccess(wid,{operations:[{method:'POST',route:'/api/workspaces/{workspace_id}/knowledge/citations/verify'}]});
  globalThis.fetch=async (url,init)=>{calls++;assert.ok(String(url).endsWith('/knowledge/citations/verify'));
    body=JSON.parse(init.body);return{ok:true,status:200,json:async()=>({verified:true})};};
  try {
    const module=loadTypeScript('api.ts',{'./accessState':access});
    const hit={source_id:mid,source_title:'Fixture',revision:2,quote:'SKU-42',snippet:'SKU-42',start:4,end:10,content_sha256:'a'.repeat(64)};
    assert.deepEqual(await module.api.verifyKnowledgeCitation(wid,hit),{verified:true});
    assert.deepEqual(body,{source_id:mid,revision:2,content_sha256:'a'.repeat(64),start:4,end:10,quote:'SKU-42'});
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;access.clearAccess();}
});

test('uploaded file revocation uses one scoped delete without a model request',async()=>{
  const oldFetch=globalThis.fetch;let calls=0;
  const access=loadTypeScript('accessState.ts');
  access.setAccess(wid,{operations:[{method:'DELETE',route:'/api/workspaces/{workspace_id}/artifacts/{artifact_id}'}]});
  globalThis.fetch=async (url,init)=>{calls++;assert.ok(String(url).endsWith('/workspaces/'+wid+'/artifacts/'+mid));
    assert.equal(init.method,'DELETE');return{ok:true,status:204};};
  try {
    const module=loadTypeScript('api.ts',{'./accessState':access});
    await module.api.revokeTextArtifact(wid,mid);
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;access.clearAccess();}
});

test('reference preview sends only explicit versioned claims and no model request',async()=>{
  const oldFetch=globalThis.fetch;let calls=0,body;
  const access=loadTypeScript('accessState.ts');
  access.setAccess(wid,{operations:[{method:'POST',route:'/api/workspaces/{workspace_id}/context-preview'}]});
  globalThis.fetch=async (url,init)=>{calls++;assert.ok(String(url).endsWith('/context-preview'));
    body=JSON.parse(init.body);return{ok:true,status:200,json:async()=>({items:[],model_context_granted:false})};};
  try {
    const module=loadTypeScript('api.ts',{'./accessState':access});
    const hit={source_id:mid,revision:2,content_sha256:'a'.repeat(64),start:4,end:10,
      quote:'SKU-42',snippet:'private extra',source_title:'Internal'};
    const note={record_id:mid,revision:3,content_sha256:'b'.repeat(64),
      quote:'private note',snippet:'more private text',kind:'fact',confidence_basis:'self_reported'};
    assert.equal((await module.api.previewReferences(wid,[hit],[note])).model_context_granted,false);
    assert.deepEqual(body,{knowledge:[{source_id:mid,revision:2,content_sha256:'a'.repeat(64),
      start:4,end:10,quote:'SKU-42'}],memory:[{record_id:mid,revision:3,content_sha256:'b'.repeat(64)}]});
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;access.clearAccess();}
});

test('paid turn submission sends only confirmed selected claims',async()=>{
  const oldFetch=globalThis.fetch;let body,calls=0;
  const access=loadTypeScript('accessState.ts');
  access.setAccess(wid,{operations:[{method:'POST',route:'/api/workspaces/{workspace_id}/conversations/{conversation_id}/turns/{turn_id}/start'}]});
  globalThis.fetch=async (url,init)=>{calls++;assert.ok(String(url).endsWith('/turns/'+mid+'/start'));
    body=JSON.parse(init.body);return{ok:true,status:202,json:async()=>({state:'queued'})};};
  try {
    const module=loadTypeScript('api.ts',{'./accessState':access});
    const hit={source_id:mid,revision:2,content_sha256:'a'.repeat(64),start:4,end:10,
      quote:'SKU-42',snippet:'do not send',source_title:'Internal'};
    await module.api.startConversationTurn(wid,mid,mid,{expected_capacity_revision:1,
      expected_price_revision:1,confirm_max_reservation_microusd:50,
      expected_context_sha256:'c'.repeat(64),
      selected_references:{knowledge:[hit],memory:[]},confirm_reference_send:true});
    assert.deepEqual(body,{expected_capacity_revision:1,expected_price_revision:1,
      confirm_max_reservation_microusd:50,expected_context_sha256:'c'.repeat(64),confirm_reference_send:true,
      selected_references:{knowledge:[{source_id:mid,revision:2,content_sha256:'a'.repeat(64),
        start:4,end:10,quote:'SKU-42'}],memory:[]}});
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;access.clearAccess();}
});

test('response readiness requests the selected turn and read grant without sending text', async () => {
  const oldFetch = globalThis.fetch;
  const access = loadTypeScript('accessState.ts');
  const summary = {ready:true,history_state:'available',omitted_prior_replies:2,context_sha256:'d'.repeat(64)};
  let calls = 0;
  globalThis.fetch = async (url, init) => {
    calls++;
    const target = new URL(String(url), 'https://agentic-company.example');
    assert.ok(target.pathname.endsWith('/workspaces/' + wid + '/conversations/' + mid + '/readiness'));
    assert.equal(target.searchParams.get('turn_id'), mid);
    assert.equal(target.searchParams.get('tool_grant_id'), wid);
    assert.ok(init?.method == null || init.method === 'GET');
    assert.equal(init?.body, undefined);
    return {ok:true,status:200,json:async()=>summary};
  };
  try {
    const module = loadTypeScript('api.ts', {'./accessState':access});
    assert.deepEqual(await module.api.conversationReadiness(wid, mid, wid, mid), summary);
    assert.equal(calls, 1);
  } finally {
    globalThis.fetch = oldFetch;
    access.clearAccess();
  }
});

test('team template preview and apply use the same scope and reviewed digest', async () => {
  const oldFetch = globalThis.fetch;
  const access = loadTypeScript('accessState.ts');
  access.setAccess(wid, {operations: [{method:'POST', route:'/api/workspaces/{wid}/organization/templates/{template_id}/apply'}]});
  const digest = 'e'.repeat(64);
  const requests = [];
  globalThis.fetch = async (url, init) => {
    assert.ok(String(url).endsWith(`/workspaces/${wid}/organization/templates/company/apply`));
    assert.equal(init.method, 'POST');
    const body = JSON.parse(init.body);
    requests.push(body);
    return {ok:true,status:body.dry_run ? 200 : 201,json:async()=>body.dry_run
      ? {template_id:'company',plan_sha256:digest,conflicts:[]}
      : {team_id:mid}};
  };
  try {
    const module = loadTypeScript('api.ts', {'./accessState':access});
    const plan = await module.api.orgPreviewTemplate(wid, 'company');
    assert.deepEqual(requests, [{dry_run:true}]);
    assert.equal((await module.api.orgApplyTemplate(wid, 'company', plan.plan_sha256)).team_id, mid);
    assert.deepEqual(requests, [{dry_run:true}, {expected_plan_sha256:digest}]);
  } finally {
    globalThis.fetch = oldFetch;
    access.clearAccess();
  }
});

test('tool grant submission carries explicit scope confirmation and bounded limits',async()=>{
  const oldFetch=globalThis.fetch;let body,calls=0;
  const access=loadTypeScript('accessState.ts');
  access.setAccess(wid,{operations:[{method:'POST',route:'/api/workspaces/{workspace_id}/organization/agents/{agent_id}/tool-grants'}]});
  globalThis.fetch=async (url,init)=>{calls++;assert.ok(String(url).endsWith('/organization/agents/'+mid+'/tool-grants'));
    body=JSON.parse(init.body);return{ok:true,status:201,json:async()=>({id:'grant'})};};
  try{
    const module=loadTypeScript('api.ts',{'./accessState':access});
    await module.api.createToolGrant(wid,mid,{request_id:mid,tool_key:'knowledge.search',
      max_calls:3,expires_in_minutes:60,confirm_workspace_data_to_agent:true});
    assert.deepEqual(body,{request_id:mid,tool_key:'knowledge.search',max_calls:3,
      expires_in_minutes:60,confirm_workspace_data_to_agent:true});
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;access.clearAccess();}
});

test('unknown Run closure sends one explicit full-reservation confirmation',async()=>{
  const oldFetch=globalThis.fetch;let body,calls=0;
  const access=loadTypeScript('accessState.ts');
  access.setAccess(wid,{operations:[{method:'POST',route:'/api/workspaces/{workspace_id}/model-runs/{run_id}/close-unknown'}]});
  globalThis.fetch=async (url,init)=>{calls++;assert.ok(String(url).endsWith('/model-runs/'+mid+'/close-unknown'));
    body=JSON.parse(init.body);return{ok:true,status:200,json:async()=>({state:'unknown',charged_microusd:42})};};
  try{
    const module=loadTypeScript('api.ts',{'./accessState':access});
    await module.api.closeUnknownModelRun(wid,mid,{request_id:mid,expected_run_version:3,
      confirm_charge_full_reservation:true});
    assert.deepEqual(body,{request_id:mid,expected_run_version:3,confirm_charge_full_reservation:true});
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;access.clearAccess();}
});

test('memory search encodes a private query without sending a model request',async()=>{
  const oldFetch=globalThis.fetch;let requested='',calls=0;
  globalThis.fetch=async url=>{calls++;requested=String(url);return{ok:true,status:200,json:async()=>({items:[]})};};
  try {
    const module=loadTypeScript('api.ts',{'./accessState':loadTypeScript('accessState.ts')});
    assert.deepEqual(await module.api.searchMemory(wid,'Café & SKU-42'),{items:[]});
    assert.ok(requested.includes('/memory/search?q='+encodeURIComponent('Café & SKU-42')));
    assert.equal(calls,1);
  }finally{globalThis.fetch=oldFetch;}
});

const { parseBudgetUsd, formatBudgetUsd } = loadTypeScript('budgetAmounts.ts');
test('budget USD conversion is exact, bounded, and rejects ambiguous numbers', () => {
  for (const [input, expected] of [['0',0],['25.12',25120000],['0.000001',1],['1000000',1000000000000]]) {
    assert.equal(parseBudgetUsd(input), expected); assert.equal(parseBudgetUsd(formatBudgetUsd(expected)), expected);
  }
  for (const input of ['', '-1', '1e3', '01', '0.0000001', '1000000.000001', 'NaN']) assert.equal(parseBudgetUsd(input), null);
});

test('a response body arriving after access invalidation cannot publish old data',async()=>{
  const previousFetch=globalThis.fetch;
  const pending=loadTypeScript('pendingReads.ts');
  const access=loadTypeScript('accessState.ts');
  const module=loadTypeScript('api.ts',{'./accessState':access,'./pendingReads':pending});
  let finishBody,bodyStarted,calls=0;
  const started=new Promise(resolve=>{bodyStarted=resolve;});
  const body=new Promise(resolve=>{finishBody=resolve;});
  globalThis.fetch=async()=>{calls++;return {ok:true,status:200,json:()=>{bodyStarted();return body;}};};
  try{
    const response=module.api.orgAgents(wid);
    await started;
    pending.invalidateReadContext();
    finishBody([{id:'old-agent',name:'Old private name',workspace_id:wid}]);
    await assert.rejects(response,error=>error.status===0&&/Access context changed/.test(error.message));
    assert.equal(calls,1);
  }finally{globalThis.fetch=previousFetch;}
});
