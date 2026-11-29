import { useEffect, useRef, useState } from 'react';
import { ActionButton } from './Access';
import {
  api, type ConversationMessage, type MemoryExcerpt, type MemoryRecord, type MemorySummaryPreview,
  type MemorySummarySelection,
} from './api';

type SummaryEditorProps = {
  workspaceId: string;
  conversationId: string;
  messages: ConversationMessage[];
  revision?: MemoryRecord;
  onSaved?: (row: MemoryRecord) => void;
};

function initialExpiry(expiry: string | null | undefined) {
  if (!expiry) return '';
  const date = new Date(expiry);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

export function ConversationSummary({ workspaceId, conversationId, messages, revision, onSaved }: SummaryEditorProps) {
  const [selectedId, setSelectedId] = useState('');
  const [excerpts, setExcerpts] = useState<MemoryExcerpt[]>(() => (revision?.source_messages ?? []).map(
    source => ({ message_id: source.id, start: source.start, end: source.end })));
  const [expiry, setExpiry] = useState(() => initialExpiry(revision?.expires_at));
  const [review, setReview] = useState<{ selection: MemorySummarySelection; result: MemorySummaryPreview; key: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [attempted, setAttempted] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const message = messages.find(row => row.id === selectedId);

  function reviseSelection(next: MemoryExcerpt[]) {
    setExcerpts(next);
    setReview(null);
    setSaved(false);
    setError('');
  }

  function captureExcerpt() {
    if (!message || !input.current) return;
    const start = Array.from(message.content.slice(0, input.current.selectionStart)).length;
    const end = Array.from(message.content.slice(0, input.current.selectionEnd)).length;
    if (end <= start || end - start > 350 || !message.content.slice(
        input.current.selectionStart, input.current.selectionEnd).trim()) {
      setError('Select between 1 and 350 characters from this message.');
      return;
    }
    reviseSelection([...excerpts.filter(excerpt => excerpt.message_id !== message.id),
      { message_id: message.id, start, end }]);
  }

  async function preview() {
    if (busy || attempted || !excerpts.length) return;
    setBusy(true);
    setReview(null);
    setError('');
    setSaved(false);
    try {
      const selection = { conversation_id: conversationId, excerpts, expires_at: expiry ? new Date(expiry).toISOString() : null };
      const result = await api.previewMemorySummary(workspaceId, selection);
      setReview({ selection, result, key: crypto.randomUUID() });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not preview the summary');
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    if (!review || busy) return;
    setBusy(true);
    setAttempted(true);
    setError('');
    try {
      const confirmation = { ...review.selection, request_id: review.key,
        expected_summary_sha256: review.result.summary_sha256, confirm_private_summary: true as const };
      const row = revision
        ? await api.reviseMemorySummary(workspaceId, revision.id, { ...confirmation, expected_version: revision.version })
        : await api.createMemorySummary(workspaceId, confirmation);
      setReview(null);
      setAttempted(false);
      setExcerpts([]);
      setSaved(true);
      onSaved?.(row);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not save the summary');
    } finally {
      setBusy(false);
    }
  }

  return <div className="conversation-form">
    <p>Select excerpts from your messages. Saved summaries are private and available in Knowledge → Memory.</p>
    <label>Source message<select value={selectedId} disabled={busy || attempted} onChange={event => setSelectedId(event.target.value)}>
      <option value="">Choose a message</option>
      {messages.map(item => <option key={item.id} value={item.id}>Message {item.sequence}</option>)}
    </select></label>
    {message && <>
      <label>Highlight the text to keep<textarea ref={input} dir="auto" readOnly value={message.content} rows={4}/></label>
      <ActionButton type="button" permission="edit" disabled={busy || attempted ||
        (excerpts.length >= 6 && !excerpts.some(excerpt => excerpt.message_id === message.id))}
        onClick={captureExcerpt}>Use selected text</ActionButton>
    </>}
    {!!excerpts.length && <ul>{excerpts.map(excerpt => <li key={excerpt.message_id}>
      {messages.some(item => item.id === excerpt.message_id)
        ? `Message ${messages.find(item => item.id === excerpt.message_id)?.sequence}` : 'Saved excerpt'}
      {' '}<button type="button" disabled={busy || attempted}
        onClick={() => reviseSelection(excerpts.filter(item => item.message_id !== excerpt.message_id))}>Remove</button>
    </li>)}</ul>}
    <label>Expires (optional)<input type="datetime-local" value={expiry} disabled={busy || attempted}
      onChange={event => { setExpiry(event.target.value); setReview(null); setSaved(false); }}/></label>
    <ActionButton type="button" permission="edit" disabled={busy || attempted || !excerpts.length}
      onClick={() => void preview()}>Review summary</ActionButton>
    {review && <div>
      <pre dir="auto" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{review.result.content}</pre>
      <ActionButton type="button" permission="edit" disabled={busy} onClick={() => void save()}>
        {attempted ? 'Retry same save' : revision ? 'Save summary revision' : 'Save private summary'}
      </ActionButton>
      {attempted && !busy && <button type="button"
        onClick={() => { setReview(null); setAttempted(false); setError(''); }}>Discard preview</button>}
    </div>}
    {error && <p role="alert">{error}</p>}
    {saved && <p role="status">Private summary saved.</p>}
  </div>;
}

export function SummaryRevision({ workspaceId, conversationId, revision, onSaved }:
  Omit<SummaryEditorProps, 'messages' | 'revision'> & { revision: MemoryRecord }) {
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [cursor, setCursor] = useState<number|null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const generation = useRef(0);

  async function load(after?: number) {
    const ticket = ++generation.current;
    setLoading(true);
    setError('');
    try {
      const page = await api.conversationMessages(workspaceId, conversationId, after);
      if (ticket !== generation.current) return;
      setMessages(rows => after ? [...rows, ...page.items] : page.items);
      setCursor(page.next_cursor);
    } catch (cause) {
      if (ticket === generation.current) setError(cause instanceof Error ? cause.message : 'Could not load source messages');
    } finally {
      if (ticket === generation.current) setLoading(false);
    }
  }

  useEffect(() => {
    void load();
    return () => { generation.current++; };
  }, [workspaceId, conversationId]);

  return <>
    <ConversationSummary workspaceId={workspaceId} conversationId={conversationId} messages={messages}
      revision={revision} onSaved={onSaved}/>
    {loading && <p role="status">Loading source messages…</p>}
    {error && <p role="alert">{error}</p>}
    {!loading && (cursor !== null || error) &&
      <button type="button" onClick={() => void load(cursor ?? undefined)}>{error ? 'Retry loading messages' : 'Load more source messages'}</button>}
  </>;
}
