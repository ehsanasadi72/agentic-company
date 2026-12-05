import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { ActionButton, useAccess } from './Access';
import { api, type AssistantAction, type ConversationReadiness, type ConversationTurn, type Project } from './api';
import { formatModelAmount } from './budgetAmounts';
import { conversationTurnStatus } from './conversationTurnStatus';
import { modelBlockers } from './modelReadiness';
import { readContextVersion } from './pendingReads';
import { createReadinessGuard, type ReadinessScope, type ReadinessSnapshot } from './readinessSnapshot';
import { agentPath, conversationPath, manualTaskPath, workspacePath } from './routes';
import { Icon } from './ui/Icon';
import SuggestedKnowledge from './SuggestedKnowledge';
import ActionReadiness from './ui/ActionReadiness';

const Markdown = lazy(() => import('./ui/SafeMarkdown'));
const contextMarker = '\n\n--- Agentic Company Assistant routing context ---\n';
const actionBlocks = /(?:^|\n)```assistant-action[ \t]*\r?\n[\s\S]*?\r?\n```(?=[ \t]*(?:\r?\n|$))/g;
const jsonBlocks = /(?:^|\n)```json[ \t]*\r?\n([\s\S]*?)\r?\n```(?=[ \t]*(?:\r?\n|$))/g;
const workConfirmations = new Set([
    'approve', 'approve the plan', 'approve and prepare', 'prepare the work', 'start this repair',
]);
export function isRepairWorkConfirmation(text:string) {
    const normalized = text.normalize('NFKC').toLowerCase().replace(/[.!]+$/,'').trim();
    return workConfirmations.has(normalized.replace(/\s+/g,' '));
}

export function assistantRequestText(content:string) {
    return content.split(contextMarker, 1)[0];
}

export function assistantReplyText(content:string) {
    return content.replace(actionBlocks, '').replace(jsonBlocks, (block, payload:string) => {
        try {
            const action = JSON.parse(payload);
            if (!action || typeof action !== 'object') return block;
            if ((action.kind==='create_repair_mission' || action.kind==='create_task') &&
                typeof action.title==='string' && typeof action.expected_result==='string') return '';
            if (action.kind==='create_agent' && typeof action.name==='string' && typeof action.role==='string') return '';
            if (action.kind==='inspect_agent' && typeof action.agent_id==='string') return '';
            if (action.kind==='consult_agent' && typeof action.agent_id==='string' && typeof action.question==='string') return '';
        } catch {
            return block;
        }
        return block;
    }).trim();
}

export function AssistantQuote({workspaceId, turn, onStarted, onNewConversation, specialist = false,
    allowRepair = false, label, outputTokens}: {
    workspaceId:string;turn:ConversationTurn;onStarted:(turn:ConversationTurn)=>void;specialist?:boolean;
    onNewConversation?:()=>void;
    allowRepair?: boolean; label?: string; outputTokens?: number;
}) {
    const access = useAccess();
    const [snapshot,setSnapshot] = useState<ReadinessSnapshot<ConversationReadiness>|null>(null);
    const [check,setCheck] = useState(0);
    const [busy,setBusy] = useState(false);
    const [followup,setFollowup] = useState<'repair'|'task'|'none'>('repair');
    const [includeSuggested,setIncludeSuggested] = useState(true);
    const inFlight = useRef(false);
    const guard = useRef(createReadinessGuard()).current;
    const context = readContextVersion();
    const scope = useRef<ReadinessScope>({workspaceId, conversationId: turn.conversation_id,
        turnId: turn.id, outputTokens, access, context});
    scope.current = {workspaceId, conversationId: turn.conversation_id, turnId: turn.id, outputTokens, access, context};
    guard.observe(scope.current);
    function currentScope() { return {...scope.current, context: readContextVersion()}; }
    function recheck() {
        guard.invalidate();
        setSnapshot(null);
        setCheck(old => old + 1);
    }
    useEffect(()=>{
        setSnapshot(null);
        if (!access?.edit) return;
        const request = guard.begin(currentScope());
        void api.conversationReadiness(workspaceId,turn.conversation_id,undefined,turn.id,outputTokens).then(value=>{
            if (guard.current(request, currentScope())) setSnapshot({request, data: value, error: ''});
        }).catch(cause=>{
            if (guard.current(request, currentScope())) setSnapshot({request, data: null,
                error: cause instanceof Error ? cause.message : 'Could not check the model and budget.'});
        });
        return () => guard.invalidate();
    },[workspaceId,turn.id,turn.conversation_id,check,access,context,outputTokens,guard]);
    useEffect(() => {
        const invalidate = () => { guard.invalidate(); setSnapshot(null); };
        window.addEventListener('agentic_company:permissions-refresh', invalidate);
        window.addEventListener('agentic_company:session-expired', invalidate);
        return () => {
            guard.invalidate();
            window.removeEventListener('agentic_company:permissions-refresh', invalidate);
            window.removeEventListener('agentic_company:session-expired', invalidate);
        };
    }, [guard]);

    const current = guard.current(snapshot?.request, currentScope()) ? snapshot : null;
    const quote = current?.data ?? null;
    const error = current?.error ?? '';
    const amount = quote?.max_reservation_microcredits ?? quote?.max_reservation_microusd;
    const suggestions = allowRepair && followup!=='none' ? [] : quote?.suggested_knowledge ?? [];
    const canConfirm = quote?.ready && quote.context_sha256 && quote.capacity_revision != null &&
        quote.price_revision != null && amount != null && quote.history_state !== 'unavailable' && !quote.attachment_blocker;
    async function confirm(startRepair = false) {
        if (!access?.edit || !canConfirm || !quote || amount == null || inFlight.current
            || (startRepair && !access.review) || !current || !guard.current(current.request, currentScope())) return;
        const request = current.request;
        inFlight.current=true;
        setBusy(true);
        try {
            const updated=await api.startConversationTurn(workspaceId,turn.conversation_id,turn.id,{
                expected_capacity_revision:quote.capacity_revision!,
                expected_price_revision:quote.price_revision!,
                output_tokens:quote.output_tokens,
                expected_context_sha256:quote.context_sha256,
                confirm_image_manifest_sha256:quote.image_input?.manifest_sha256,
                prepare_repair_plan: allowRepair && followup==='repair' ? true : undefined,
                save_proposed_task: allowRepair && followup==='task' ? true : undefined,
                start_repair_after_scope: allowRepair && followup==='repair' && startRepair ? true : undefined,
                ...(includeSuggested && suggestions.length ? {
                    selected_references:{knowledge:suggestions,memory:[]},confirm_reference_send:true,
                } : {}),
                ...(quote.reservation_currency==='codex_credit' ? {confirm_max_reservation_microcredits:amount}
                    : {confirm_max_reservation_microusd:amount}),
            });
            if (guard.current(request, currentScope())) {
                guard.invalidate();
                setSnapshot(null);
                onStarted(updated);
            }
        } catch (cause) {
            if (guard.current(request, currentScope())) setSnapshot({request: guard.begin(currentScope()), data: null,
                error: cause instanceof Error ? cause.message : 'Could not queue the request.'});
        } finally {
            inFlight.current=false;
            setBusy(false);
        }
    }
    if (!access) return <p role="status">Model request setup is unavailable while workspace access is being checked.</p>;
    if (!access.edit) return <section className="assistant-quote" aria-label="Model request"><ActionReadiness workspaceId={workspaceId} action="assistant_reply" scope={{conversation_id: turn.conversation_id, turn_id: turn.id}} title="Assistant action readiness"/><p className="quiet">An editor can approve this model request.</p></section>;
    return <section className="assistant-quote" aria-label="Model request">
      <ActionReadiness workspaceId={workspaceId} action="assistant_reply" scope={{conversation_id: turn.conversation_id, turn_id: turn.id}} title="Assistant action readiness"/>
      {canConfirm && amount != null ? <>
        <div><strong>{label ?? (specialist ? 'Specialist response' : 'Assistant response')}</strong>
          <p>Maximum reservation for this reply is {formatModelAmount(amount,quote.reservation_currency)}.</p>
          <p>The conversation context{quote.image_input && <> and {quote.image_input.image_count} attached {quote.image_input.image_count === 1 ? 'image' : 'images'}</>} will be shared with {quote.recipient_name
            ? <bdi>{quote.recipient_name}</bdi> : 'the configured model provider'}.</p></div>
        {allowRepair && <label className="assistant-repair-consent">
          <span>After the Assistant replies</span>
          <select disabled={busy} value={followup} onChange={event=>setFollowup(event.currentTarget.value as typeof followup)}>
            <option value="repair">Save a proposed repair plan</option>
            <option value="task">Save one proposed task</option>
            <option value="none">Reply only</option>
          </select>
        </label>}
        <SuggestedKnowledge sources={suggestions} enabled={includeSuggested} onChange={setIncludeSuggested}/>
        {quote.knowledge_suggestions_unavailable && <p role="status">Matching Knowledge excerpts could not be loaded.</p>}
        <ActionButton className="assistant-send" type="button" disabled={busy} onClick={()=>void confirm()}>
          {busy ? 'Queuing…' : specialist ? 'Confirm specialist request' : quote.image_input ? 'Analyze attached images' : 'Confirm model request'}
        </ActionButton>
        {allowRepair && followup==='repair' && access.review && <div>
          <ActionButton type="button" disabled={busy} onClick={()=>void confirm(true)}>Analyze and prepare repair</ActionButton>
          <p>When the project is confirmed, this also approves the internal plan and assigns available specialists. Execution and release require their own decisions.</p>
        </div>}
      </> : !error && quote?.history_blocker === 'PRIOR_TURN_UNRESOLVED' ? <>
        <p role="status">Your message is saved. An earlier request is still pending or has an unknown result, so this reply is on hold.</p>
        {onNewConversation && <ActionButton type="button" onClick={onNewConversation}>Start a new conversation</ActionButton>}
        <button type="button" onClick={recheck}>Check again</button>
      </> : error || quote ? <>
        <p role={error ? 'alert' : 'status'}>{error || (quote?.attachment_blocker === 'ATTACHMENT_MODEL_UNVERIFIED' ?
          'Image analysis has not been verified for the selected model.' : quote?.attachment_blocker === 'ATTACHMENT_INPUT_TOO_LARGE' ?
          'Images in a request can total up to 4 MiB.' : quote?.attachment_blocker === 'ATTACHMENT_TYPE_UNSUPPORTED' ?
          'This model request accepts PNG, JPEG and WebP attachments.' : quote?.attachment_blocker ?
          'A saved attachment is unavailable for analysis.' : quote?.history_state === 'unavailable' ?
          'The saved conversation context is unavailable.' : modelBlockers[quote?.setup_blocker ?? ''] ?? 'Check the agent model, limits and workspace budget.')}</p>
        <button type="button" onClick={recheck}>Check setup again</button>
        {!error && quote?.setup_blocker && <a href={workspacePath(workspaceId,'settings') +
          (quote.setup_blocker.startsWith('BUDGET_') ? '#model-budget' : '#model-settings')}>Open model settings</a>}
      </> : <p role="status">Checking the model and budget…</p>}
    </section>;
}

function RepairProjectPicker({workspaceId, busy, onSave, approved}: {
    workspaceId:string;busy:boolean;onSave:(projectId:string)=>void;approved:boolean;
}) {
    const [projects,setProjects] = useState<Project[]>([]);
    const [cursor,setCursor] = useState<string|null>(null);
    const [loaded,setLoaded] = useState(false);
    const [loading,setLoading] = useState(false);
    const [error,setError] = useState('');
    const [selected,setSelected] = useState('');
    async function load(after?:string) {
        setLoading(true);
        setError('');
        try {
            const page = await api.projects(workspaceId,after);
            const visible = page.items.filter(project=>project.status==='active');
            setProjects(current=>after ? [...current,...visible] : visible);
            setCursor(page.next_cursor);
            setLoaded(true);
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : 'Could not load projects.');
        } finally {
            setLoading(false);
        }
    }
    return <details className="assistant-repair-project" onToggle={event=>{
        if (event.currentTarget.open && !loaded && !loading && !error) void load();
    }}>
      <summary>Choose Project</summary>
      {loading && <p role="status">Loading projects…</p>}
      {error && <p role="alert">{error} <button type="button" onClick={()=>void load(cursor ?? undefined)}>Try again</button></p>}
      {loaded && projects.length===0 && !cursor && <p>No active projects are available.</p>}
      {projects.length>0 && <div className="assistant-repair-picker-controls">
        <label>Target Project
          <select value={selected} dir="auto" onChange={event=>setSelected(event.target.value)} disabled={busy}>
            <option value="">Select Project</option>
            {projects.map(project=><option key={project.id} value={project.id}>{project.name}</option>)}
          </select>
        </label>
        <ActionButton type="button" disabled={!selected || busy} onClick={()=>onSave(selected)}>
          {approved ? 'Set Project and prepare tasks' : 'Set Project'}
        </ActionButton>
      </div>}
      {cursor && <button type="button" disabled={loading} onClick={()=>void load(cursor)}>Load more projects</button>}
    </details>;
}

export function AssistantActions({workspaceId,turnId,archived,refreshKey,onWorkPlan,onActionApplied}: {
    workspaceId:string;turnId:string;archived:boolean;refreshKey?:string;
    onWorkPlan?:(turnId:string,version:string|null,projectId:string|null,missionId:string|null)=>void;
    onActionApplied?:() => void;
}) {
    const [items,setItems] = useState<AssistantAction[]|null>(null);
    const [error,setError] = useState('');
    const [revision,setRevision] = useState(0);
    const [busy,setBusy] = useState<number|null>(null);
    const [repairPending,setRepairPending] = useState(false);
    const [taskPending,setTaskPending] = useState(false);
    const [coordination,setCoordination] = useState('');
    const writing = useRef(false);
    const queued = repairPending || taskPending || (items?.some(item=>item.consultation?.state==='queued') ?? false);
    useEffect(()=>{
        let current=true;
        const refresh=()=>{void api.assistantActions(workspaceId,turnId).then(page=>{
            if (current) {
                setItems(page.items);
                const repair = page.items.find(item=>item.kind==='create_repair_mission' &&
                    ['proposed','approved'].includes(item.mission_state ?? ''));
                onWorkPlan?.(turnId,repair?.kind==='create_repair_mission' ? repair.plan_sha256 ?? null : null,
                    repair?.kind==='create_repair_mission' ? repair.project_id : null, repair?.target_id ?? null);
                setRepairPending(!!page.repair_pending);
                setTaskPending(!!page.task_pending);
                setError('');
            }
        }).catch(cause=>{if (current) setError(cause.message);});};
        refresh();
        const timer=queued ? window.setInterval(()=>{if (!document.hidden) refresh();},3000) : undefined;
        return ()=>{current=false;window.clearInterval(timer);};
    },[workspaceId,turnId,revision,queued,refreshKey,onWorkPlan]);

    async function apply(item:AssistantAction, projectId?:string) {
        if (writing.current || archived || (item.target_id && item.kind!=='create_repair_mission')) return;
        writing.current=true;
        setBusy(item.index);
        setError('');
        try {
            const result = await api.applyAssistantAction(workspaceId,turnId,item.index,item.proposal_hash,item.kind==='create_repair_mission'
                ? {prepare_repair_plan:true,repair_project_id:projectId} : undefined);
            if (result.coordination) setCoordination(result.coordination);
            setRevision(value=>value+1);
            onActionApplied?.();
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : 'Could not apply this action.');
        } finally {
            writing.current=false;
            setBusy(null);
        }
    }
    function consultationStarted(index:number, result:ConversationTurn) {
        setItems(old=>old?.map(item=>item.index===index ? {...item,consultation:result} : item) ?? null);
    }
    return <div className="assistant-proposals">
      {error && <p role="alert">{error} <button type="button" onClick={()=>setRevision(old=>old+1)}>Refresh actions</button></p>}
      {coordination && <div role="status"><Suspense fallback={<p>{coordination}</p>}><Markdown text={coordination}/></Suspense></div>}
      {items?.map(item=>{
        if (item.kind==='inspect_agent') return item.agent && <section className="assistant-proposal" key={item.index}>
          <strong><Icon name="agent" size={16}/> <a dir="auto" href={agentPath(workspaceId,item.agent.id)}>{item.agent.name}</a></strong>
          <p dir="auto">{item.agent.role} · {item.agent.enabled ? 'Enabled' : 'Disabled'}</p>
          {!!item.agent.capabilities.length && <p dir="auto">{item.agent.capabilities.join(' · ')}</p>}
        </section>;
        const task=item.kind==='create_task';
        const repair=item.kind==='create_repair_mission';
        const agent=item.kind==='create_agent';
        const title=task || repair ? item.title : agent ? item.name : item.agent?.name ?? 'Specialist unavailable';
        const label=task ? 'Create task' : agent ? 'Create disabled agent' : 'Prepare consultation';
        const link=item.target_id && (task ? manualTaskPath(workspaceId,item.target_id)
          : repair ? workspacePath(workspaceId,'missions',item.target_id)
          : agent ? agentPath(workspaceId,item.target_id) : conversationPath(workspaceId,item.target_id));
        return <section className="assistant-proposal" key={item.index}>
          <strong><Icon name={task || repair ? 'tasks' : agent ? 'agent' : 'chat'} size={16}/> <span dir="auto">{title}</span></strong>
          <p dir="auto">{task || repair ? item.expected_result : agent ? item.role : item.question}</p>
          {repair ? <>
            <p dir="auto">{item.target_id && item.project_name ? `Project: ${item.project_name}` : item.plan_prepared && item.can_choose_project
              ? 'Which site is affected? Reply with its Project name or choose below.' : 'Confirm the target Project before starting work.'}</p>
            {repairPending && !item.plan_prepared && <p role="status">Preparing the repair plan…</p>}
            {link && <a href={link}>{item.plan_prepared ? 'Open repair plan' : 'Open saved mission'}</a>}
            {item.plan_prepared && item.project_name && item.mission_state === 'proposed' &&
              <p>Select this mission above, then reply “Approve and prepare” to approve this plan and assign available specialists.</p>}
            {!archived && !repairPending && !item.plan_prepared && <ActionButton type="button"
              disabled={busy!==null} onClick={()=>void apply(item)}>{busy===item.index ? 'Saving…' : 'Prepare repair plan'}</ActionButton>}
            {!archived && !repairPending && item.can_choose_project && <RepairProjectPicker workspaceId={workspaceId}
              busy={busy!==null} approved={item.mission_state==='approved'} onSave={projectId=>void apply(item,projectId)}/>}
          </> : link ? <a href={link}>{task ? 'Open saved task' : agent ? 'Open disabled profile' : 'Open specialist conversation'}</a> : <>
            <p>{task ? 'Assigned to you and visible in workspace tasks.' : agent ?
              'An admin can save this profile as disabled.' : 'Only this question will be sent to the specialist.'}</p>
            {task&&taskPending&&<p role="status">Saving the proposed task…</p>}
            {!archived && !(task&&taskPending) && <ActionButton permission={agent ? 'manage' : 'edit'} type="button"
              disabled={busy!==null || (!task && !agent && !item.agent?.enabled)} onClick={()=>void apply(item)}>
              {busy===item.index ? 'Saving…' : label}
            </ActionButton>}
          </>}
          {item.consultation && (item.consultation.state==='blocked' && !item.consultation.run_id && !archived ?
            <AssistantQuote key={item.consultation.id} workspaceId={workspaceId} turn={item.consultation} specialist
              onStarted={result=>consultationStarted(item.index,result)}/> :
            item.consultation.response_available && item.consultation.response_text ?
            <div className="assistant-specialist-reply" dir="auto"><Suspense fallback={<p>{item.consultation.response_text}</p>}>
              <Markdown text={item.consultation.response_text}/></Suspense></div> :
            <p role="status">{conversationTurnStatus(item.consultation.state,item.consultation.response_available)}</p>)}
        </section>;
      })}
    </div>;
}
