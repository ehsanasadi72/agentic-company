import { useEffect, useRef, useState } from 'react';
import { ActionButton, ActionForm, useAccess } from './Access';
import { api } from './api';
import './TaskTags.css';

export default function TaskTags({workspaceId, taskId, onChanged}: {
    workspaceId: string;
    taskId: string;
    onChanged?: () => void;
}) {
    const access = useAccess();
    const [tags, setTags] = useState<string[] | null>(null);
    const [draft, setDraft] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const generation = useRef(0);
    async function load() {
        const ticket = ++generation.current;
        setError('');
        try {
            const result = await api.taskTags(workspaceId, taskId);
            if (ticket === generation.current) setTags(result.tags);
        } catch (cause) {
            if (ticket === generation.current) setError(cause instanceof Error ? cause.message : 'Tags are unavailable.');
        }
    }
    useEffect(() => {
        void load();
        return () => { generation.current++; };
    }, [workspaceId, taskId]);
    async function change(label: string, remove = false) {
        if (!access?.edit || busy || !label) return;
        setBusy(true);
        setError('');
        const ticket = ++generation.current;
        try {
            const result = await (remove ? api.removeTaskTag(workspaceId, taskId, label) : api.addTaskTag(workspaceId, taskId, label));
            if (ticket !== generation.current) return;
            setTags(result.tags);
            if (!remove) setDraft('');
            onChanged?.();
        } catch (cause) {
            if (ticket === generation.current) setError(cause instanceof Error ? cause.message : 'Unable to change tags.');
        } finally {
            if (ticket === generation.current) setBusy(false);
        }
    }
    return <section className="task-tags" aria-label="Task tags">
      <strong>Tags</strong>
      {tags && <>
        {tags.length ? <ul aria-label="Assigned tags">{tags.map(label => <li key={label}><span dir="auto">{label}</span>
          <ActionButton type="button" aria-label={`Remove tag ${label}`} disabled={busy} onClick={() => void change(label, true)}>×</ActionButton>
        </li>)}</ul> : <p>No tags yet.</p>}
        {access?.edit && <ActionForm className="task-tag-form" onSubmit={event => {event.preventDefault(); void change(draft.trim());}}>
          <input aria-label="Tag name" dir="auto" maxLength={40} placeholder="e.g. SEO" value={draft} disabled={busy} onChange={event => setDraft(event.target.value)}/>
          <ActionButton type="submit" disabled={busy || !draft.trim()}>Add tag</ActionButton>
        </ActionForm>}
      </>}
      {error && <p role="alert">{error} {!tags && <button type="button" onClick={() => void load()}>Retry</button>}</p>}
      {!tags && !error && <p role="status">Loading tags…</p>}
    </section>;
}
