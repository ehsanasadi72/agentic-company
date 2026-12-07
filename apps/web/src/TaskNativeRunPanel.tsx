import { useCallback, useEffect, useRef, useState } from 'react';
import { ActionButton, useAccess } from './Access';
import { api, ApiError, type MissionTask, type TaskNativeConfirmation, type TaskNativeQuote,
  type TaskNativeQuoteRequest, type TaskNativeRun, type TaskNativeInputRequest } from './api';
import { readContextVersion } from './pendingReads';
import { conversationPath } from './routes';

type Props = {
  workspaceId: string; missionId: string; task: MissionTask;
  refreshTask: () => void | Promise<unknown>;
};
type Draft = { quote: TaskNativeQuote; confirmation: TaskNativeConfirmation };

function answerValue(input: TaskNativeInputRequest, text: string): string | number | boolean | undefined {
  const key = input.answer_schema.required[0];
  const field = input.answer_schema.properties[key];
  if (!field) return undefined;
  if (field.type === 'boolean') return text === 'true' ? true : text === 'false' ? false : undefined;
  if (field.type === 'string') {
    const length = Array.from(text).length;
    if (length < (field.minLength ?? 0) || length > (field.maxLength ?? 2000) ||
        ((field.minLength ?? 0) > 0 && !text.trim()) || text.includes('\u0000') ||
        (field.enum && !field.enum.includes(text))) return undefined;
    return text;
  }
  if (!text.trim()) return undefined;
  const number = Number(text);
  if (!Number.isFinite(number) || (field.type === 'integer' && !Number.isSafeInteger(number)) ||
      number < (field.minimum ?? -Infinity) || number > (field.maximum ?? Infinity)) return undefined;
  return number;
}

function settled(run: TaskNativeRun) {
  return ['completed', 'cancelled'].includes(run.state) && run.settlement_state === 'settled';
}

export default function TaskNativeRunPanel({ workspaceId, missionId, task, refreshTask }: Props) {
  const access = useAccess();
  const [status, setStatus] = useState<TaskNativeRun | null | undefined>();
  const [draft, setDraft] = useState<Draft | null>(null);
  const [outputTokens, setOutputTokens] = useState('128');
  const [consent, setConsent] = useState(false);
  const [note, setNote] = useState('');
  const [answerText, setAnswerText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [uncertain, setUncertain] = useState(false);
  const epoch = useRef(0);
  const pending = useRef(false);
  const accessRef = useRef(access);
  accessRef.current = access;
  const identity = [workspaceId, missionId, task.id, task.version].join(':');
  const identityRef = useRef(identity);
  identityRef.current = identity;

  const load = useCallback(async () => {
    const ticket = epoch.current;
    const generation = readContextVersion();
    const scope = identity;
    try {
      const row = await api.taskNativeRun(workspaceId, missionId, task.id);
      if (epoch.current !== ticket || generation !== readContextVersion() || identityRef.current !== scope ||
          !accessRef.current) return;
      setStatus(row);
      if (!draft && row && ['paused', 'completed', 'cancelled', 'unknown'].includes(row.state)) setUncertain(false);
      if (row && draft && row.quote_sha256 === draft.quote.quote_sha256) {
        setDraft(null); setConsent(false); setUncertain(false);
      }
    } catch (cause) {
      if (epoch.current === ticket && generation === readContextVersion() && identityRef.current === scope &&
          accessRef.current) setError(cause instanceof Error ? cause.message : 'Could not load native Task Run');
    }
  }, [workspaceId, missionId, task.id, identity, draft]);

  useEffect(() => {
    // Every exact Task generation/access boundary invalidates its quote.
    ++epoch.current; pending.current = false;
    setStatus(undefined); setDraft(null); setConsent(false); setNote(''); setAnswerText('');
    setUncertain(false); setError(''); setBusy(false);
    const invalidate = () => {
      ++epoch.current; pending.current = false;
      setStatus(undefined); setDraft(null); setConsent(false); setUncertain(false);
      setNote(''); setAnswerText(''); setError(''); setBusy(false);
    };
    window.addEventListener('agentic_company:permissions-refresh', invalidate);
    window.addEventListener('agentic_company:session-expired', invalidate);
    return () => {
      ++epoch.current; pending.current = false;
      window.removeEventListener('agentic_company:permissions-refresh', invalidate);
      window.removeEventListener('agentic_company:session-expired', invalidate);
    };
  }, [identity, access?.role, access?.edit]);

  useEffect(() => {
    if (access) void load();
    // Refresh on Task/access identity changes, not on quote edits.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [identity, access?.role, access?.edit]);

  async function action(work: (current: () => boolean) => Promise<void>, mutation = false) {
    if (!accessRef.current?.edit || pending.current) return;
    pending.current = true;
    const ticket = epoch.current, generation = readContextVersion(), scope = identity;
    const current = () => epoch.current === ticket && generation === readContextVersion() &&
      identityRef.current === scope && !!accessRef.current?.edit;
    setBusy(true); setError('');
    try { await work(current); }
    catch (cause) {
      if (current()) {
        setError(cause instanceof Error ? cause.message : 'Native Task action unavailable');
        if (mutation && cause instanceof ApiError && cause.status === 0) setUncertain(true);
      }
    } finally {
      if (current()) { pending.current = false; setBusy(false); }
    }
  }

  const input = status?.input_request;
  const inputKey = input?.answer_schema.required[0];
  const inputField = input && inputKey ? input.answer_schema.properties[inputKey] : undefined;
  const answer = input ? answerValue(input, answerText) : undefined;
  useEffect(() => { setAnswerText(''); }, [input?.decision_sha256]);
  const canAnswer = !!input?.can_answer && task.state === 'active' && input.task_id === task.id &&
    input.task_version === task.version && input.task_attempt === task.attempts && task.attempts < task.attempt_limit;
  const tokens = Number(outputTokens);
  const readyState = ['pending', 'active', 'needs_changes'].includes(task.state);
  const nextAttempt = task.state === 'active' ? task.attempts : task.attempts + 1;
  const canQuote = !!task.owner_agent_id && readyState && nextAttempt <= task.attempt_limit &&
    !task.prerequisite_ids.length && !task.dependency_blockers?.length &&
    !task.waiting_for_delegated_child_ids.length && !task.consultation_id &&
    status !== undefined && (!status || (settled(status) && status.task_attempt < nextAttempt));
  const canRework = status && status.decision_kind !== 'input_required' && settled(status) && task.state === 'active' &&
    status.task_version === task.version && status.task_attempt === task.attempts && task.attempts < task.attempt_limit;

  const resume = status?.resume_candidate;
  const canResume = !!resume && status?.state === 'paused' && task.state === 'active' &&
    status.task_version === task.version && status.task_attempt === task.attempts;
  const canPause = !!status?.can_pause && task.state === 'active' &&
    status.task_version === task.version && status.task_attempt === task.attempts;

  async function pause() {
    if (!status || !canPause || uncertain) return;
    await action(async current => {
      const row = await api.taskNativePause(workspaceId, missionId, task.id, {
        expected_task_version: task.version, run_id: status.run_id, confirm: true,
      });
      if (current()) { setStatus(row); setUncertain(false); }
    }, true);
  }

  async function quote() {
    await action(async current => {
      const request: TaskNativeQuoteRequest = canResume && resume ? {
        expected_task_version: task.version, output_tokens: resume.output_token_bound,
        model_preset: resume.model_preset, resume_from_run_id: resume.run_id,
      } : canAnswer && input && inputKey && answer !== undefined ? {
        expected_task_version: task.version, output_tokens: input.output_token_bound, model_preset: input.model_preset,
        input_resolution: { run_id: input.run_id, decision_sha256: input.decision_sha256,
          answer: { [inputKey]: answer } },
      } : {
        expected_task_version: task.version, output_tokens: tokens, model_preset: 'default',
      };
      if ((canAnswer && !request.input_resolution) || (canResume && !request.resume_from_run_id)) return;
      const result = await api.taskNativeQuote(workspaceId, missionId, task.id, request);
      if (!current()) return;
      setDraft({ quote: result, confirmation: { ...request, request_id: crypto.randomUUID(),
        expected_quote_sha256: result.quote_sha256, confirm_reservation_amount: result.reservation_amount,
        budget_unit: result.budget_unit, confirm_provider_send: true,
        ...(result.resume_checkpoint_sha256 ? {expected_resume_checkpoint_sha256: result.resume_checkpoint_sha256} : {}) } });
      setConsent(false); setUncertain(false);
    });
  }

  async function admit() {
    if (!draft || !consent || draft.confirmation.expected_task_version !== task.version) return;
    await action(async current => {
      const result = await api.taskNativeAdmit(workspaceId, missionId, task.id, draft.confirmation);
      if (!current()) return;
      setStatus(result); setDraft(null); setConsent(false); setUncertain(false);
      await refreshTask();
    }, true);
  }

  async function rework() {
    if (!status || !canRework || note.trim().length < 10) return;
    await action(async current => {
      await api.taskNativeRework(workspaceId, missionId, task.id, {
        expected_task_version: task.version, run_id: status.run_id, note: note.trim(), confirm: true,
      });
      if (!current()) return;
      setNote(''); setDraft(null); setConsent(false); setUncertain(false);
      await refreshTask();
    }, true);
  }

  if (!access) return null;
  return <section className="task-evidence-index" aria-label="Native Task execution">
    <h4>Native Task execution</h4>
    <p>One explicitly confirmed text Run for the assigned Agent. No tools, external changes, QA approval or release.</p>
    {status === undefined ? <p role="status">{error ? 'Native Run status unavailable. Refresh before continuing.' : 'Reading the saved native Run…'}</p> : status ? <>
      <dl>
        <div><dt>Run</dt><dd>{status.state} · Attempt {status.task_attempt} · Task v{status.task_version}</dd></div>
        <div><dt>Reservation</dt><dd>{status.reservation_amount} millionths of {status.budget_unit} · {status.settlement_state}</dd></div>
        {status.blocker && <div><dt>Blocker</dt><dd>{status.blocker}</dd></div>}
        {status.response_sha256 && <div><dt>Output</dt><dd>Recorded response. Attach and independently review it in Task Documents; delivery is not yet verified.</dd></div>}
      </dl>
      <a href={conversationPath(workspaceId, status.conversation_id)}>Open exact private Run conversation</a>
      {status.resume_checkpoint_sha256 && <p>Continued the same Task attempt from Run <code>{status.root_run_id?.slice(0, 12)}</code> · checkpoint <code>{status.resume_checkpoint_sha256.slice(0, 12)}</code>.</p>}
      {status.state === 'unknown' && <p role="status">Reconcile the unknown outcome before admitting new work.</p>}
      {status.state === 'paused' && !resume && <p role="status">No further checkpoint continuation is available for this Run.</p>}
      {status.decision_kind === 'input_required' && <p role="status">Waiting for required input. This question is not an attachable document or a completed Task.</p>}
      {status.decision_kind === 'input_required' && !input && <p>The original input request is not current for this Task. Refresh its exact generation.</p>}
    </> : <p>No native Run recorded for your Task access.</p>}
    <div className="mission-task-actions">
      <button type="button" disabled={busy} onClick={() => {
        void (async () => {
          try { await refreshTask(); await load(); }
          catch (cause) { if (accessRef.current && identityRef.current === identity) setError(cause instanceof Error ? cause.message : 'Refresh failed'); }
        })();
      }}>Refresh Task and native Run</button>
    </div>
    {input && !draft && <section aria-label="Required Task input">
      <h5>Required input</h5>
      <p dir="auto">{input.question}</p>
      <small>Task v{input.task_version} · Attempt {input.task_attempt} · Exact request {input.decision_sha256.slice(0, 12)}</small>
      {!input.can_answer && <p role="status">The bounded Task attempt allowance is exhausted. No further provider send is available.</p>}
      {canAnswer && access.edit && inputField && <><label>{inputField.title}
        {inputField.description && <small>{inputField.description}</small>}
        {inputField.enum || inputField.type === 'boolean' ?
          <select aria-label={inputField.title} value={answerText} disabled={busy || uncertain}
            onChange={event => setAnswerText(event.target.value)}>
            <option value="">Choose an answer</option>
            {(inputField.enum ?? ['true','false']).map(value => <option key={value} value={value}>{value}</option>)}
          </select> : inputField.type === 'string' ?
          <textarea dir="auto" rows={3} maxLength={inputField.maxLength ?? 2000} value={answerText} disabled={busy || uncertain}
            onChange={event => setAnswerText(event.target.value)}/> :
          <input type="number" step={inputField.type === 'integer' ? 1 : 'any'} min={inputField.minimum} max={inputField.maximum}
            value={answerText} disabled={busy || uncertain} onChange={event => setAnswerText(event.target.value)}/>}
      </label>
      <small>Submitting the answer for review creates a new quote only. Confirm its exact context and reservation to start one new bounded attempt.</small>
      <ActionButton type="button" permission="edit" disabled={busy || uncertain || answer === undefined}
        onClick={() => { void quote(); }}>Review answer and next attempt quote</ActionButton></>}
    </section>}
    {canPause && !draft && !uncertain && access.edit && <div className="mission-task-actions">
      <ActionButton type="button" permission="edit" disabled={busy} onClick={() => { void pause(); }}>
        {status?.state === 'queued' ? 'Pause queued Task Run' : 'Request safe-boundary pause'}
      </ActionButton>
      <small>A sent or uncertain provider call is not replayable.</small>
    </div>}
    {canResume && !draft && !uncertain && access.edit && <div className="mission-task-actions">
      <ActionButton type="button" permission="edit" disabled={busy} onClick={() => { void quote(); }}>
        Review resume quote for current attempt
      </ActionButton>
      <small>Resume is a new bounded Run in the same Task attempt, not a new Task attempt.</small>
    </div>}
    {canQuote && !draft && !uncertain && access.edit && <>
      <label>Maximum output tokens <input type="number" min={1} max={2048} step={1} value={outputTokens}
        onChange={event => setOutputTokens(event.target.value)} disabled={busy}/></label>
      <ActionButton type="button" permission="edit" disabled={busy || !Number.isInteger(tokens) || tokens < 1 || tokens > 2048}
        onClick={() => { void quote(); }}>Review native execution quote</ActionButton>
    </>}
    {draft && <>
      <p>Attempt {draft.quote.task_attempt} · Task v{draft.quote.task_version} · {draft.quote.input_token_bound} input / {draft.quote.output_token_bound} output tokens.</p>
      {draft.confirmation.input_resolution && <p>Continue the same Task using the validated answer in a new bounded Run. The original question Run remains settled and unchanged.</p>}
      {draft.confirmation.resume_from_run_id && <p>Same Task attempt and original context. Parent Run <code>{draft.confirmation.resume_from_run_id.slice(0, 12)}</code> · checkpoint <code>{draft.quote.resume_checkpoint_sha256?.slice(0, 12)}</code> · settled parent cost {draft.quote.parent_settled_amount} millionths of {draft.quote.budget_unit}. One new reservation of the unused allowance; no change to Task version.</p>}
      <label>Exact Task context to send <textarea readOnly rows={7} value={draft.quote.prompt} dir="auto"/></label>
      <p>Maximum reservation: {draft.quote.reservation_amount} millionths of {draft.quote.budget_unit}.</p>
      <label><input type="checkbox" checked={consent} disabled={busy}
        onChange={event => setConsent(event.target.checked)}/> Confirm this exact context and reservation for one provider send.</label>
      <div className="mission-task-actions">
        <ActionButton type="button" permission="edit" disabled={!consent || busy || draft.confirmation.expected_task_version !== task.version}
          onClick={() => { void admit(); }}>{uncertain ? 'Repeat exact confirmation' : draft.confirmation.resume_from_run_id ? 'Confirm resume current attempt' : draft.confirmation.input_resolution ? 'Confirm answer and queue next attempt' : 'Admit native Task Run'}</ActionButton>
        <button type="button" disabled={busy || uncertain} onClick={() => { setDraft(null); setConsent(false); }}>Discard quote</button>
      </div>
    </>}
    {canRework && access.edit && !draft && <>
      <label>Rework feedback <textarea rows={2} maxLength={1000} value={note}
        onChange={event => setNote(event.target.value)} disabled={busy} dir="auto"/></label>
      <ActionButton type="button" permission="edit" disabled={busy || uncertain || note.trim().length < 10}
        onClick={() => { void rework(); }}>Request a new bounded attempt</ActionButton>
      <small>This records feedback only. A new provider send requires a new quote and explicit confirmation.</small>
    </>}
    {uncertain && <p role="status">The mutation outcome is uncertain. Refresh saved state before proceeding; no automatic retry was made.</p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
