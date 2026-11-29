import { useEffect, useRef, useState } from 'react';
import { ActionButton } from './Access';
import { api, type WorkInboxItem } from './api';
import { manualTaskPath, taskPath } from './routes';
import { workCardState } from './workBoard';

export default function RelatedTasksSearch({workspaceId, addContext, disabled}: {
    workspaceId:string;
    addContext:(text:string) => void;
    disabled:boolean;
}) {
    const [query, setQuery] = useState('');
    const [result, setResult] = useState<{items:WorkInboxItem[];next_cursor:string|null} | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const generation = useRef(0);
    useEffect(() => () => { generation.current++; }, [workspaceId]);
    async function search() {
        const q = query.trim();
        if (!q || loading) return;
        const ticket = ++generation.current;
        setLoading(true);
        setError('');
        setResult(null);
        try {
            const page = await api.workInbox(workspaceId, undefined, {q});
            if (ticket === generation.current) setResult(page);
        } catch (cause) {
            if (ticket === generation.current) setError(cause instanceof Error ? cause.message : 'Unable to find tasks.');
        } finally {
            if (ticket === generation.current) setLoading(false);
        }
    }
    return <details className="conversation-related-tasks">
      <summary>Find related tasks</summary>
      <form className="conversation-form" onSubmit={event => {event.preventDefault(); void search();}}>
        <label>Search workspace tasks<input dir="auto" type="search" maxLength={120} value={query} onChange={event => setQuery(event.target.value)}/></label>
        <button type="submit" disabled={loading || !query.trim()}>Search tasks</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {loading && <p role="status">Searching…</p>}
      {result && (result.items.length ? <>
        <ul>{result.items.slice(0, 8).map(item => <li key={item.id}><a dir="auto" href={item.mission_id ?
          taskPath(workspaceId, item.mission_id, item.id) : manualTaskPath(workspaceId, item.id)} target="_blank" rel="noopener">{item.title}</a>
          <small>{workCardState(item.state, item.unfinished_prerequisites).label}</small>
          <ActionButton type="button" disabled={disabled} onClick={() => addContext([
            'Related task: ' + item.title,
            'State: ' + workCardState(item.state, item.unfinished_prerequisites).label,
            ...(item.expected_result ? ['Expected result: ' + item.expected_result] : []),
          ].join('\n'))}>Add to message</ActionButton>
        </li>)}</ul>
        {(result.items.length > 8 || result.next_cursor) && <p>Showing the first 8 matches.</p>}
      </> : <p>No matching tasks.</p>)}
    </details>;
}
