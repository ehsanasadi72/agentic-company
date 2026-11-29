import { useRef, useState, type FormEvent } from 'react';
import { ActionButton, ActionForm, useAccess } from './Access';
import { api, type MissionTask, type TaskWorkReport } from './api';
import { conversationAttachment } from './managedArtifactMedia';
import { workReportLabels } from './taskStatus';

export function WorkReportAttachment({ workspaceId, report }: { workspaceId: string; report: TaskWorkReport }) {
  const artifact = report.artifact;
  return artifact ? <a
    href={`/api/workspaces/${encodeURIComponent(workspaceId)}/artifacts/${encodeURIComponent(artifact.id)}/content`}
    dir="auto" download={artifact.filename}>{artifact.filename}</a> : <small>Attachment unavailable</small>;
}

export default function TaskWorkReports({ task, refresh }: { task: MissionTask; refresh: () => Promise<void> }) {
  const [kind, setKind] = useState<TaskWorkReport['kind']>('reproduction');
  const [summary, setSummary] = useState('');
  const [revision, setRevision] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState('');
  const fileInput = useRef<HTMLInputElement>(null);
  const upload = useRef<{ file: File; id: string } | null>(null);
  const submission = useRef<{ payload: string; id: string } | null>(null);
  const inFlight = useRef(false);
  const access = useAccess();
  const reports = task.work_reports ?? [];

  async function record(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current || !file) return;
    const attachment = conversationAttachment(file);
    if (!attachment) { setFeedback('Choose a supported text, PDF or image file.'); return; }
    if (upload.current?.file !== file) upload.current = { file, id: crypto.randomUUID() };
    inFlight.current = true;
    setSaving(true);
    setFeedback('');
    try {
      const artifact = await api.uploadArtifact(task.workspace_id, attachment.file, attachment.mediaType, upload.current.id, 'workspace');
      const body = {
        expected_plan_sha256: task.plan_sha256, expected_version: task.version, kind,
        summary: summary.trim(), source_revision: revision.trim() || undefined,
        artifact_id: artifact.id, artifact_sha256: artifact.sha256,
      };
      const payload = JSON.stringify(body);
      if (submission.current?.payload !== payload) submission.current = { payload, id: crypto.randomUUID() };
      await api.recordTaskWork(task.workspace_id, task.mission_id, task.id, { ...body, request_id: submission.current.id });
      if (fileInput.current) fileInput.current.value = '';
      setFile(null);
      setSummary('');
      setRevision('');
      setFeedback('Work evidence recorded.');
      await refresh();
    } catch (error) {
      setFeedback(error instanceof Error ? error.message : 'Could not record work evidence.');
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  }

  return <section className="task-evidence-index task-work-reports" aria-label="Reported work">
    <h4>Reported work</h4>
    {reports.length === 0 ? <p>No work has been reported.</p> : <ul>
      {reports.map(report => <li key={report.id}>
        <strong>{workReportLabels[report.kind]}</strong>
        {' · '}<time dateTime={report.created_at}>{new Date(report.created_at).toLocaleString()}</time>
        <p dir="auto">{report.summary}</p>
        <WorkReportAttachment workspaceId={task.workspace_id} report={report}/>
        <details>
          <summary>Evidence details</summary>
          <p>Submitted by a workspace editor or operator · Task revision {report.task_version}</p>
          {report.source_revision && <p>Source revision <code dir="ltr">{report.source_revision}</code></p>}
          <p>Attachment SHA-256 <code dir="ltr">{report.artifact_sha256}</code></p>
        </details>
      </li>)}
    </ul>}
    {access?.edit && reports.length < 12 && <details>
      <summary>Record work evidence</summary>
      <ActionForm className="mission-task-create" onSubmit={record}>
        <p>The report and file will be visible to workspace members. Share sanitized evidence.</p>
        <fieldset className="task-work-report-fields" disabled={saving}>
          <label>Evidence type <select value={kind} onChange={event => setKind(event.target.value as TaskWorkReport['kind'])}>
            <option value="reproduction">Reproduction</option>
            <option value="patch_candidate">Patch candidate</option>
            <option value="local_validation">Local test results</option>
          </select></label>
          <label>Summary <textarea dir="auto" rows={3} required minLength={10} maxLength={1800} value={summary}
            onChange={event => setSummary(event.target.value)}/></label>
          <label>Full source revision (optional) <input autoComplete="off" maxLength={64} value={revision}
            pattern="(?:[0-9a-f]{40}|[0-9a-f]{64})" onChange={event => setRevision(event.target.value)}/></label>
          <label>Evidence file <input ref={fileInput} type="file" required
            accept=".txt,.md,.csv,.html,.htm,.pdf,.png,.jpg,.jpeg,.webp" onChange={event => setFile(event.target.files?.[0] ?? null)}/></label>
          <ActionButton disabled={saving || !file || summary.trim().length < 10}>{saving ? 'Recording…' : 'Share and record evidence'}</ActionButton>
        </fieldset>
        {feedback && <p role="status">{feedback}</p>}
      </ActionForm>
    </details>}
  </section>;
}
