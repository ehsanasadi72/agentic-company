import { ActionButton, useAccess } from './Access';
import { useEffect, useState } from 'react';
import { api, ApiError, type TaskFunctionalQA, type TaskDevelopment } from './api';
import {taskPath, workspacePath} from './routes';

type Props = { workspaceId: string; missionId: string; taskId: string; taskVersion: number; readOnly?: boolean };

export default function TaskFunctionalQAPanel({ workspaceId, missionId, taskId, taskVersion, readOnly=false }: Props) {
  const access = useAccess();
  const [loaded,setLoaded]=useState(false);
  const [development, setDevelopment] = useState<TaskDevelopment | null>(null);
  const [qa, setQa] = useState<TaskFunctionalQA | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [draftReview, setDraftReview] = useState<{evidence: string; note: string} | null>(null);
  const [resolvedLink, setResolvedLink] = useState<{query:string; evidence:string} | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [revision,setRevision]=useState(0);
  const [checkedAt,setCheckedAt]=useState<string|null>(null);
  const [pollingPaused,setPollingPaused]=useState(false);

  useEffect(() => {
    let active = true;
    let inFlight=false, polls=0, pending=true;
    setLoaded(false); setDevelopment(null); setQa(null); setError(null);setCheckedAt(null);setPollingPaused(false);
    const reload = () => {
      if(document.hidden||inFlight||!pending)return;
      if(polls>=30){setPollingPaused(true);return;}
      inFlight=true;polls++;
      void Promise.all([
        api.taskDevelopment(workspaceId, missionId, taskId),
        api.taskFunctionalQA(workspaceId, missionId, taskId),
      ]).then(([dev, current]) => {
        if((dev&&dev.task_id!==taskId)||(current&&current.task_id!==taskId)||
          (dev?.execution_id&&current&&current.execution_id!==dev.execution_id))throw new Error('Evidence references do not match this Task execution');
        if (active) { setDevelopment(dev); setQa(current); setError(null); setLoaded(true);setCheckedAt(new Date().toISOString());
          pending=['queued','running','executing','waiting_for_execution','static_qa_pending','patch_pending'].includes(dev?.state??'')||['queued','leased'].includes(current?.state??''); }
      }).catch(cause => {
        if (!active) return;
        pending=false; setDevelopment(null); setQa(null);
        setError(cause instanceof ApiError && cause.status === 409
          ? 'Review updated version. The current source and QA evidence must match before review.'
          : 'Task QA status unavailable. No empty or successful state is assumed.');
        setLoaded(true);
      }).finally(()=>{inFlight=false;});
    };
    reload();
    const timer = window.setInterval(reload, 6000);
    document.addEventListener('visibilitychange',reload);
    return () => { active = false; window.clearInterval(timer);document.removeEventListener('visibilitychange',reload); };
  }, [workspaceId, missionId, taskId, taskVersion, revision, access]);

  const ready = loaded && !error && development?.state === 'functional_qa_required';
  const reviewPending = qa?.state === 'functional_qa_ready_for_independent_review' || qa?.state === 'functional_qa_failed';
  const reviewEvidence = qa && qa.evidence_run_id ? [qa.job_id, qa.evidence_run_id, qa.version, qa.source_sha256].join(':') : '';
  const reviewNote = draftReview?.evidence === reviewEvidence ? draftReview.note : '';
  const link = new URLSearchParams(window.location.search);
  const pinnedReview = link.get('review') === 'functional_qa';
  const appliedThisDecision = resolvedLink?.query === window.location.search && resolvedLink.evidence === reviewEvidence;
  const staleReview = pinnedReview && !appliedThisDecision && loaded && !error && (!qa || link.get('job') !== qa.job_id ||
    link.get('version') !== String(qa.version) || link.get('receipt') !== qa.evidence_run_id ||
    link.get('revision') !== qa.source_sha256);
  async function request() {
    if (busy || readOnly || !ready || qa) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.queueTaskFunctionalQA(workspaceId, missionId, taskId, taskVersion);
      setRevision(value=>value+1);
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Functional QA unavailable');
    } finally { setBusy(false); }
  }

  async function review(verdict: 'accepted' | 'changes_required') {
    if (busy || staleReview || error || readOnly || !reviewPending || !access?.review || qa?.review_blocker ||
      !qa?.evidence_run_id || reviewNote.trim().length < 4) return;
    setBusy(true);
    setActionError(null);
    try {
      const reviewed = await api.reviewTaskFunctionalQA(workspaceId, missionId, taskId, {
        job_id: qa.job_id, evidence_run_id: qa.evidence_run_id, expected_version: qa.version,
        verdict, note: reviewNote.trim(), confirm: true,
      });
      if (pinnedReview) setResolvedLink({query:window.location.search,
        evidence:[reviewed.job_id, reviewed.evidence_run_id, reviewed.version, reviewed.source_sha256].join(':')});
      setQa(reviewed);
      setDraftReview(null);
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setActionError('Review updated version. Check the current QA evidence before making a decision.');
        setRevision(value => value + 1);
      } else {
        setActionError(e instanceof Error ? e.message : 'Functional QA review unavailable');
      }
    } finally { setBusy(false); }
  }

  return <div className="mission-task-status" role="region" aria-label="Task Functional QA">
    <div className="mission-task-row">
      <strong>Code QA & Evidence</strong>
      <button type="button" disabled={busy} onClick={()=>setRevision(value=>value+1)}>Refresh QA evidence</button>
    </div>
    {staleReview && <p role="status">Review updated version. This decision link references earlier evidence.{' '}
      <a href={taskPath(workspaceId, missionId, taskId) + '#task-qa-' + taskId}>Open current QA evidence</a></p>}
    {checkedAt&&<p><small>Last checked <time dateTime={checkedAt}>{new Date(checkedAt).toLocaleTimeString()}</time>{pollingPaused?' · Automatic refresh paused. Refresh to check again.':''}</small></p>}
    {!loaded && <p role="status">Loading Task QA evidence…</p>}
    {loaded && !error && !staleReview && <><p>Developer: {development?.state?.replaceAll('_', ' ') ?? 'not requested'}
      {' '}· Static QA: {development?.static_qa_state ?? 'not run'}</p>
    {development&&<dl className="task-code-evidence"><div><dt>Proposed change</dt><dd>{development.patch_state?.replaceAll('_',' ')??'Status unavailable'}</dd></div><div><dt>Execution</dt><dd>{development.execution_state?.replaceAll('_',' ')??(development.execution_id?'Status unavailable':'Not requested')}</dd></div></dl>}
    {development?.execution_state==='interrupted'&&<p role="status">The execution outcome needs reconciliation. Inspect the recorded evidence before attempting another change.</p>}
    {development?.patch_id&&<a href={workspacePath(workspaceId,'missions',missionId)+'#delivery-'+missionId}>Inspect the Mission’s code proposal and delivery evidence</a>}
    {qa ? <>
      <p>Functional QA: <strong>{qa.state.replaceAll('_', ' ')}</strong>
        {' '}· Tests: {qa.functional_tests}</p>
      <small>Evidence: {qa.evidence_run_id ?? 'not available'}
        {' '}· Attempts: {qa.attempts}</small>
      {qa.result && <p>{qa.result.tests_passed} passed · {qa.result.tests_failed} failed · {qa.result.tests_skipped} skipped</p>}
      {qa.artifact && <details>
        <summary>Artifact revision · {qa.artifact.revision_sha256.slice(0, 12)}</summary>
        <p>{qa.artifact.storage === 'archived' ? 'Archived input snapshot' : 'Worktree-bound snapshot'}</p>
        <p>Snapshot: <code dir="ltr">{qa.artifact.revision_sha256}</code></p>
        <ul>{qa.artifact.files.map(file => <li key={file.path}><code dir="ltr">{file.path}</code> · <code title={file.sha256}>{file.sha256.slice(0, 12)}</code></li>)}</ul>
      </details>}
      {qa.review && <div>
        <p><strong>{qa.review.verdict === 'accepted' ? 'QA accepted' : 'Changes required'}</strong> · Independent review ·{' '}
          {qa.review.reviewer_ref && <span>{qa.review.reviewer_is_current_user ? 'You' : 'Reviewer ' + qa.review.reviewer_ref} · </span>}
          <time dateTime={qa.review.reviewed_at}>{new Date(qa.review.reviewed_at).toLocaleString()}</time></p>
        <p dir="auto">{qa.review.note}</p>
      </div>}
      {reviewPending && <p>Awaiting independent review.</p>}
      {reviewPending && qa.review_blocker === 'QA_AUTHENTICATED_HUMAN_REQUIRED' && <p>Sign in as a reviewer to record a decision.</p>}
      {reviewPending && qa.review_blocker === 'QA_SELF_REVIEW_FORBIDDEN' && <p>A reviewer outside the patch request and approval must record the decision.</p>}
      {reviewPending && qa.review_blocker === 'QA_PATCH_PARTICIPANTS_UNAVAILABLE' && <p>Recorded patch participants are required for independent review.</p>}
      {reviewPending && !staleReview && !qa.review_blocker && !readOnly && access?.mode === 'oidc' && access.review && <div className="mission-task-consult">
        <label>QA review note <textarea dir="auto" value={reviewNote} maxLength={4000}
          onChange={event => {setActionError(null);setDraftReview({evidence: reviewEvidence, note: event.target.value});}} /></label>
        <div className="mission-task-actions">
          {qa.functional_tests === 'passed' && <ActionButton permission="review" type="button" disabled={busy || reviewNote.trim().length < 4} onClick={() => void review('accepted')}>Accept QA evidence</ActionButton>}
          <ActionButton permission="review" type="button" disabled={busy || reviewNote.trim().length < 4} onClick={() => void review('changes_required')}>Request changes</ActionButton>
        </div>
      </div>}
    </> : <>
      <p>Functional tests: not run. Operator-pinned recipe and an isolated runner are required.</p>
      {ready && !readOnly && <ActionButton permission="edit" type="button" disabled={busy} onClick={() => { void request(); }}>
        {busy ? 'Requesting QA…' : 'Request trusted Functional QA'}
      </ActionButton>}
    </>}
    {development?.functional_qa_blocker && <p>QA evidence: {development.functional_qa_blocker.replaceAll('_', ' ').toLowerCase()}.</p>}
    {development?.artifact && <p>Delivery artifact: <code dir="ltr">{development.artifact.file_path}</code>{development.artifact.source_sha256 && <> · Revision <code dir="ltr">{development.artifact.source_sha256}</code></>}</p>}
    {development?.reviewed_functional_evidence && <p>Independent functional evidence accepted for the recorded revision. This is not deployment or release approval.</p>}
    {development&&<details><summary>Recorded code references</summary>{development.patch_id&&<p>Proposal: <code dir="ltr">{development.patch_id}</code></p>}{development.execution_id&&<p>Execution: <code dir="ltr">{development.execution_id}</code></p>}{development.error_code&&<p>Reason: <code dir="ltr">{development.error_code}</code></p>}<p>An execution reference alone does not prove a successful change.</p></details>}
    </>}
    {(error || actionError) && <p role="alert">{error || actionError}</p>}
  </div>;
}
