import {useEffect, useRef, useState} from 'react';
import {api, type ConversationReadiness, type ConversationTurn, type OrgAgent, type RunInspection} from './api';
import {ActionButton, useAccess} from './Access';
import {conversationPath} from './routes';
import {formatModelAmount} from './budgetAmounts';
import {readContextVersion} from './pendingReads';

const PROMPT = 'This is a synthetic configuration test. In three short sentences, state your role, describe how you handle an ambiguous request, and explain when you ask for human review. Do not request tools or external information.';
const OUTPUT_LIMIT = 256;
type Prepared = {id:string; turn:ConversationTurn; quote:ConversationReadiness};
function requestKeys() {return {conversation:crypto.randomUUID(), message:crypto.randomUUID(), turn:crypto.randomUUID()};}

export default function AgentTestSession({workspaceId,agent}:{workspaceId:string;agent:OrgAgent}) {
  const access = useAccess();
  const keys = useRef(requestKeys());
  const generation = useRef(0);
  const [prepared,setPrepared] = useState<Prepared|null>(null);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [conversationId,setConversationId] = useState('');
  const [queued,setQueued] = useState(false);
  const [testTurnId,setTestTurnId] = useState('');
  const [observed,setObserved] = useState<{turn:ConversationTurn;run:RunInspection}|null>(null);
  useEffect(()=>{
    const reset=()=>{generation.current++;keys.current=requestKeys();setPrepared(null);setConversationId('');setQueued(false);setTestTurnId('');setObserved(null);setBusy(false);setError('');};
    reset();
    window.addEventListener('agentic_company:permissions-refresh', reset);
    window.addEventListener('agentic_company:session-expired', reset);
    return ()=>{generation.current++;window.removeEventListener('agentic_company:permissions-refresh',reset);window.removeEventListener('agentic_company:session-expired',reset);};
  },[workspaceId,agent.id,agent.version]);
  async function prepare(){
    if(busy||!agent.enabled||!access?.edit)return;
    const ticket=++generation.current, context=readContextVersion(), ids=keys.current;
    const current=()=>generation.current===ticket&&context===readContextVersion();
    setBusy(true);setError('');setPrepared(null);
    try {
      const session=await api.createConversation(workspaceId,{request_id:ids.conversation,title:'Synthetic Agent configuration test',agent_id:agent.id,test_agent_version:agent.version});
      if(!current())return;setConversationId(session.id);
      const message=await api.createConversationMessage(workspaceId,session.id,{request_id:ids.message,content:PROMPT});
      if(!current())return;
      const turn=await api.createConversationTurn(workspaceId,session.id,{request_id:ids.turn,message_id:message.id});
      if(!current())return;
      setTestTurnId(turn.id);
      if(turn.run_id){setQueued(true);return;}
      const quote=await api.conversationReadiness(workspaceId,session.id,undefined,turn.id,OUTPUT_LIMIT);
      if(current())setPrepared({id:session.id,turn,quote});
    } catch(cause){if(current())setError(cause instanceof Error?cause.message:'Could not prepare test');}
    finally{if(generation.current===ticket)setBusy(false);}
  }
  async function start(){
    if(!prepared||busy||queued||!access?.edit)return;
    const {id,turn,quote}=prepared;
    const cost=quote.max_reservation_microcredits??quote.max_reservation_microusd;
    if(!quote.ready||!quote.context_sha256||quote.capacity_revision==null||quote.price_revision==null||cost==null||quote.output_tokens!==OUTPUT_LIMIT)return;
    const ticket=++generation.current, context=readContextVersion();
    setBusy(true);setError('');
    try {
      await api.startConversationTurn(workspaceId,id,turn.id,{
        expected_capacity_revision:quote.capacity_revision,expected_price_revision:quote.price_revision,
        model_preset:'default',expected_model_preset_version:quote.model_preset_version??0,
        output_tokens:OUTPUT_LIMIT,expected_context_sha256:quote.context_sha256,
        ...(quote.reservation_currency==='codex_credit'?{confirm_max_reservation_microcredits:cost}:{confirm_max_reservation_microusd:cost}),
      });
      if(generation.current===ticket&&context===readContextVersion()){setQueued(true);setPrepared(null);}
    }catch(cause){if(generation.current===ticket&&context===readContextVersion())setError(cause instanceof Error?cause.message:'Could not start test');}
    finally{if(generation.current===ticket)setBusy(false);}
  }
  async function inspect(){
    if(!conversationId||!testTurnId||busy||!access)return;
    const ticket=++generation.current, context=readContextVersion();
    const current=()=>generation.current===ticket&&context===readContextVersion();
    setBusy(true);setError('');setObserved(null);
    try {
      const page=await api.conversationTurns(workspaceId,conversationId);
      if(!current())return;
      const turn=page.items.find(item=>item.id===testTurnId&&item.conversation_id===conversationId);
      if(!turn?.run_id)throw new Error('No recorded Run for this test yet.');
      const run=await api.inspectConversationRun(workspaceId,conversationId,testTurnId);
      if(!current())return;
      if(run.id!==turn.run_id||run.turn_state!==turn.state)throw new Error('Test state changed. Refresh the recorded result.');
      setObserved({turn,run});
    }catch(cause){if(current())setError(cause instanceof Error?cause.message:'Could not inspect test');}
    finally{if(generation.current===ticket)setBusy(false);}
  }
  const quote=prepared?.quote;
  const cost=quote?.max_reservation_microcredits??quote?.max_reservation_microusd;
  const ready=!!quote?.ready&&!!quote.context_sha256&&quote.capacity_revision!=null&&quote.price_revision!=null&&cost!=null&&quote.output_tokens===OUTPUT_LIMIT;
  return <section aria-label="Synthetic Agent test">
    <p>Profile version {agent.version}. A private, one-message test with no Project, attachments, selected Knowledge, Memory or read-tool grants. Configured advisory skills may be included in the native prompt. No external effects are authorized.</p>
    <details><summary>Review the fixed synthetic prompt</summary><p>{PROMPT}</p></details>
    <p>At most {OUTPUT_LIMIT} output tokens. Preparing a session does not dispatch a model. A single response is not certification of behavior.</p>
    {!queued&&<ActionButton permission="edit" type="button" disabled={busy||!agent.enabled} onClick={()=>void prepare()}>{prepared?'Refresh test quote':'Prepare test quote'}</ActionButton>}
    {quote&&<div role="status">{ready?<><p>Recipient: {quote.recipient_name??'Configured provider'}. Maximum reservation: {formatModelAmount(cost,quote.reservation_currency)}.</p>
      <ActionButton permission="edit" type="button" disabled={busy} onClick={()=>void start()}>Confirm cost and queue one test</ActionButton></>:<p>Test blocked: {quote.setup_blocker??'Check current model, capacity and budget.'}</p>}</div>}
    {queued&&<div>
      <p role="status">Test submitted. Read the recorded result without dispatching another model call.</p>
      <button type="button" disabled={busy||!access||!testTurnId} onClick={()=>void inspect()}>{observed?'Refresh recorded result':'Inspect recorded result'}</button>
      {observed&&<div aria-label="Recorded test evidence">
        <p>Run state: {observed.run.state}. Turn state: {observed.turn.state}.</p>
        {observed.turn.response_available&&observed.turn.response_text!==null&&<p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{observed.turn.response_text}</p>}
        {observed.turn.blocked_reason&&<p>Blocker: {observed.turn.blocked_reason}</p>}
        {observed.run.state==='unknown'&&<p>Provider outcome is unknown. This inspection does not retry the test or release its reservation.</p>}
        <p>Input tokens: {observed.run.input_tokens_used??'Not recorded'}. Output tokens: {observed.run.output_tokens_used??'Not recorded'}.</p>
        {observed.run.reservation&&<p>Reservation state: {observed.run.reservation.state}. Recorded reservation: {formatModelAmount(observed.run.reservation.reserved_microcredits??observed.run.reservation.reserved_microusd,observed.run.reservation.currency)}.</p>}
        <details><summary>Recorded context and call evidence</summary>
          <p>Run ID: {observed.run.id}</p>
          <p>Context: {observed.run.native?.input_refs.context_sha256??'Not recorded'}</p>
          <p>Price revision: {observed.run.native?.input_refs.price_revision_id??'Not recorded'}. Capacity revision: {observed.run.native?.input_refs.capacity_revision_id??'Not recorded'}.</p>
          <p>Recorded skill revisions: {observed.run.prompt_skills?.revisions.map(item=>item.slug+' v'+item.version).join(', ')||'None recorded'}.</p>
          <p>Recorded model calls: {observed.run.model_calls?.length??'Not recorded'}. Recorded tool calls: {observed.run.tool_calls.length}{observed.run.tool_calls_truncated?'+':''}.</p>
        </details>
      </div>}
    </div>}
    {conversationId&&<a href={conversationPath(workspaceId,conversationId)}>Open private test conversation</a>}
    {error&&<p role="alert">{error}</p>}
  </section>;
}
