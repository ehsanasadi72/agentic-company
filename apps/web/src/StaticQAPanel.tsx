import { ActionButton } from './Access';
import { useEffect, useState } from 'react';
import { api, type StaticQA } from './api';
import './StaticQAPanel.css';

export default function StaticQAPanel({ workspaceId, missionId, executionId }: {
  workspaceId: string; missionId: string; executionId: string;
}) {
  const [audit, setAudit] = useState<StaticQA | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setAudit(null);
    setLoading(true);
    void api.qaStatus(workspaceId, missionId)
      .then(result => { if (active) setAudit(result); })
      .catch(() => { if (active) setError('Could not load QA evidence'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [workspaceId, missionId, executionId]);

  useEffect(() => {
    if (!audit || !['queued', 'running'].includes(audit.state)) return;
    let active = true;
    const handle = window.setInterval(() => {
      void api.qaStatus(workspaceId, missionId)
        .then(result => { if (active) setAudit(result); })
        .catch(() => { if (active) setError('Could not refresh QA'); });
    }, 2500);
    return () => { active = false; window.clearInterval(handle); };
  }, [audit?.state, workspaceId, missionId]);

  async function perform(retry: boolean) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const result = retry
        ? await api.retryStaticQA(workspaceId, missionId)
        : await api.requestStaticQA(workspaceId, missionId);
      setAudit(result);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'QA request was not accepted');
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <p className="static-qa-wait">Loading independent checks…</p>;

  return <section className="static-qa" aria-label="Independent static QA">
    <div className="static-qa-title">
      <strong>Independent static QA</strong>
      {audit && <span>{audit.state.replaceAll('_', ' ')}</span>}
    </div>
    <p>Verifies the exact applied file against stored execution evidence. It never runs untrusted code or marks this Mission delivered.</p>
    {error && <p className="mission-error" role="alert">{error}</p>}
    {!audit && <ActionButton permission="edit" disabled={busy} onClick={() => { void perform(false); }}>Check artifact safely</ActionButton>}
    {audit && <>
      {audit.report ? <>
        <ul>{audit.report.checks.map((check, index) =>
          <li key={index}>{check.name}: <strong>{check.status}</strong> <span>({check.code})</span></li>
        )}</ul>
        <small>Evidence fingerprint: {audit.report.evidence_sha256.slice(0, 16)}…</small>
      </> : <p>Waiting for the read-only QA worker{audit.error_code ? ` · ${audit.error_code}` : ''}.</p>}
      {audit.state === 'interrupted' && audit.attempts < 2 &&
        <ActionButton permission="edit" disabled={busy} onClick={() => { void perform(true); }}>Retry interrupted QA</ActionButton>}
      <p className="static-qa-warning">Functional tests: NOT RUN. Release readiness: NO. A successful syntax or hash check is not a QA PASS.</p>
    </>}
  </section>;
}
