import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { useAccess } from './Access';
import { api, ApiError, type WorkDiscussionComment, type WorkDiscussionPage } from './api';
import { readContextVersion } from './pendingReads';
import './TaskDiscussion.css';

type Draft = { body: string; artifactId: string; editId?: string; version?: number };
const blank = (): Draft => ({ body: '', artifactId: '' });
// Tab-memory drafts only; do not use localStorage, URLs or a server draft store.
const drafts = new Map<string, Draft>();
function forgetDrafts() { drafts.clear(); }
if (typeof window !== 'undefined') {
  window.addEventListener('agentic_company:session-expired', forgetDrafts);
  window.addEventListener('agentic_company:permissions-refresh', forgetDrafts);
}
const validId = (id: string) => !id || /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id);

export default function TaskDiscussion({ workspaceId, taskId, artifacts = [] }: {
  workspaceId: string; taskId: string; artifacts?: { id: string; filename: string }[];
}) {
  const access = useAccess();
  const canEdit = access?.edit === true;
  const draftKey = JSON.stringify([readContextVersion(), workspaceId, taskId]);
  const [draft, setDraft] = useState<Draft>(() => drafts.get(draftKey) ?? blank());
  const [page, setPage] = useState<WorkDiscussionPage | null>(null);
  const [cursors, setCursors] = useState<(string | undefined)[]>([undefined]);
  const cursor = cursors[cursors.length - 1];
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [removeId, setRemoveId] = useState<string | null>(null);
  const [denied, setDenied] = useState(false);
  const sequence = useRef(0);
  const inFlight = useRef(false);
  const mounted = useRef(false);
  const submission = useRef<{ payload: string; id: string } | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);

  function changeDraft(next: Draft) {
    setDraft(next);
    if (!next.body && !next.artifactId && !next.editId) drafts.delete(draftKey);
    else {
      drafts.set(draftKey, next);
      if (drafts.size > 20) drafts.delete(drafts.keys().next().value!);
    }
  }

  const refresh = useCallback(async (showLoading = false) => {
    const ticket = ++sequence.current;
    if (!access) {
      setPage(null); setLoading(false); return;
    }
    if (showLoading) { setPage(null); setLoading(true); }
    try {
      const result = await api.workDiscussion(workspaceId, taskId, cursor);
      if (ticket !== sequence.current) return;
      setPage(result); setError(''); setDenied(false);
    } catch (cause) {
      if (ticket !== sequence.current) return;
      setPage(null);
      const lostAccess = cause instanceof ApiError && [401, 403, 404].includes(cause.status);
      setDenied(lostAccess);
      if (lostAccess) { drafts.delete(draftKey); setDraft(blank()); }
      setError(cause instanceof Error ? cause.message : 'Discussion unavailable.');
    } finally {
      if (ticket === sequence.current) setLoading(false);
    }
  }, [workspaceId, taskId, cursor, access, draftKey]);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  useEffect(() => {
    setDraft(drafts.get(draftKey) ?? blank());
    submission.current = null;
  }, [draftKey]);
  useEffect(() => {
    if (!access) { setPage(null); setDraft(blank()); drafts.delete(draftKey); }
    void refresh(true);
    const recheck = () => { if (!document.hidden && !inFlight.current) void refresh(); };
    const clearAccess = () => {
      ++sequence.current; drafts.clear(); submission.current = null;
      setPage(null); setDraft(blank()); setCursors([undefined]); setDenied(true); setNotice(''); setRemoveId(null); setLoading(false);
    };
    window.addEventListener('agentic_company:permissions-refresh', clearAccess);
    window.addEventListener('agentic_company:session-expired', clearAccess);
    const timer = window.setInterval(recheck, 30000);
    window.addEventListener('focus', recheck);
    document.addEventListener('visibilitychange', recheck);
    return () => {
      ++sequence.current; window.clearInterval(timer);
      window.removeEventListener('agentic_company:permissions-refresh', clearAccess);
      window.removeEventListener('agentic_company:session-expired', clearAccess);
      window.removeEventListener('focus', recheck);
      document.removeEventListener('visibilitychange', recheck);
    };
  }, [refresh, access, draftKey]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canEdit || denied || inFlight.current || !draft.body.trim() || !validId(draft.artifactId.trim())) return;
    const payload = { body: draft.body.trim(), artifact_id: draft.artifactId.trim() || null };
    await save(draft.editId, draft.version, payload);
  }

  async function save(id: string | undefined, version: number | undefined,
                      payload: { body: string; artifact_id: string | null; tombstone?: boolean }) {
    if (!canEdit || denied || inFlight.current) return;
    const signature = JSON.stringify([workspaceId, taskId, id, version, payload]);
    if (submission.current?.payload !== signature) submission.current = { payload: signature, id: crypto.randomUUID() };
    const requestId = submission.current.id;
    const context = readContextVersion();
    inFlight.current = true;
    setBusy(true); setNotice('');
    try {
      if (id && version !== undefined) {
        await api.changeWorkComment(workspaceId, taskId, id, { ...payload, request_id: requestId, expected_version: version });
      } else {
        await api.createWorkComment(workspaceId, taskId, { ...payload, request_id: requestId });
      }
      if (!mounted.current || context !== readContextVersion()) return;
      submission.current = null;
      if (!payload.tombstone || draft.editId === id) changeDraft(blank());
      setRemoveId(null);
      setNotice(payload.tombstone ? 'Comment removed from discussion.' : 'Human comment saved.');
      if (cursors.length > 1 && !id) setCursors([undefined]);
      else await refresh();
      heading.current?.focus();
    } catch (cause) {
      if (!mounted.current || context !== readContextVersion()) return;
      if (cause instanceof ApiError && [401, 403].includes(cause.status)) {
        setPage(null); setDenied(true); changeDraft(blank());
      } else if (cause instanceof ApiError && cause.status === 404) {
        // An unavailable attachment or comment does not imply lost Task access.
        await refresh();
        if (!mounted.current || context !== readContextVersion()) return;
      }
      setNotice(cause instanceof Error ? cause.message : 'Comment was not saved.');
      // Do not automatically retry a mutation whose outcome is unknown.
    } finally {
      inFlight.current = false;
      if (mounted.current) setBusy(false);
    }
  }

  function beginEdit(item: WorkDiscussionComment) {
    changeDraft({ body: item.body ?? '', artifactId: item.artifact?.id ?? '', editId: item.id, version: item.version });
    setRemoveId(null); setNotice(item.reference_unavailable ? 'The unavailable attachment will not be carried into this revision.' : '');
    input.current?.focus();
  }

  return <section className="work-discussion" aria-label="Human task discussion">
    <h3 ref={heading} tabIndex={-1}>Discussion</h3>
    <p>Shared human comments for this Task. They are not Agent replies, execution instructions or approval evidence. Do not copy private Assistant content here.</p>
    <div className="work-discussion-actions">
      <button type="button" disabled={loading || busy || !access} onClick={() => void refresh(true)}>Refresh discussion</button>
    </div>
    {!access ? <p role="status">Checking access…</p> : loading ? <p role="status">Loading discussion…</p> :
      error ? <p role="alert">{error}</p> : page?.items.length ? <ul>
        {page.items.map(item => <li key={item.id}>
          <div className="work-discussion-meta">
            <strong dir="auto">{item.author_name}{item.author_is_current_user ? ' (you)' : ''}</strong>
            <time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time>
            {item.version > 1 && !item.tombstone && <small>Edited {new Date(item.updated_at).toLocaleString()}</small>}
          </div>
          {item.tombstone ? <p>Comment removed.</p> : <>
            <p className="work-discussion-body" dir="auto">{item.body}</p>
            {item.artifact && <a dir="auto" download={item.artifact.filename}
              href={'/api/workspaces/' + encodeURIComponent(workspaceId) + '/artifacts/' + encodeURIComponent(item.artifact.id) + '/content'}>
              {item.artifact.filename}</a>}
            {item.reference_unavailable && <small>Linked artifact no longer available.</small>}
            {canEdit && item.author_is_current_user && <div className="work-discussion-actions">
              <button type="button" disabled={busy || item.version >= 50} onClick={() => beginEdit(item)}>Edit</button>
              {removeId === item.id ? <>
                <span>Remove this comment from the shared discussion?</span>
                <button type="button" disabled={busy} onClick={() => void save(item.id, item.version,
                  { body: '', artifact_id: null, tombstone: true })}>Confirm removal</button>
                <button type="button" disabled={busy} onClick={() => setRemoveId(null)}>Cancel</button>
              </> : <button type="button" disabled={busy} onClick={() => setRemoveId(item.id)}>Remove</button>}
            </div>}
          </>}
        </li>)}
      </ul> : page ? <p>No comments on this Task yet.</p> : null}
    {page && <div className="work-discussion-actions">
      {cursors.length > 1 && <button type="button" disabled={busy} onClick={() => setCursors(old => old.slice(0, -1))}>Newer comments</button>}
      {page.next_cursor && <button type="button" disabled={busy} onClick={() => setCursors(old => [...old, page.next_cursor!])}>Older comments</button>}
    </div>}
    {canEdit && !denied && <form onSubmit={submit} className="work-discussion-form">
      <label>{draft.editId ? 'Edit your comment (revision ' + draft.version + ')' : 'Add a human comment'}
        <textarea ref={input} dir="auto" rows={4} maxLength={4000} required disabled={busy}
          value={draft.body} onChange={event => changeDraft({ ...draft, body: event.target.value })}/></label>
      <label>Shared artifact ID (optional)
        <input dir="ltr" maxLength={36} value={draft.artifactId} disabled={busy}
          onChange={event => changeDraft({ ...draft, artifactId: event.target.value })}
          aria-invalid={!validId(draft.artifactId.trim())}/></label>
      {artifacts.length > 0 && <label>Choose a recorded work attachment
        <select value={artifacts.some(item => item.id === draft.artifactId) ? draft.artifactId : ''} disabled={busy}
          onChange={event => changeDraft({ ...draft, artifactId: event.target.value })}>
          <option value="">Choose an attachment</option>
          {artifacts.map(item => <option key={item.id} value={item.id}>{item.filename}</option>)}
        </select></label>}
      <p>Only current, workspace-shared artifacts can be linked; private files are never shared by a comment.</p>
      <div className="work-discussion-actions">
        <button type="submit" disabled={busy || !draft.body.trim() || !validId(draft.artifactId.trim())}>
          {busy ? 'Saving…' : draft.editId ? 'Save revision' : 'Post comment'}</button>
        {draft.editId && <button type="button" disabled={busy} onClick={() => { changeDraft(blank()); heading.current?.focus(); }}>Cancel edit</button>}
      </div>
    </form>}
    {notice && <p role="status">{notice}</p>}
  </section>;
}
