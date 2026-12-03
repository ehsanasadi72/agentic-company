import { useEffect, useRef, useState } from 'react';
import { api, type WorkSearchResults } from './api';
import { knowledgeSourcePath, manualTaskPath, taskPath } from './routes';
import { readContextVersion } from './pendingReads';
import { UiButton } from './ui/Primitives';

export default function WorkSearch({ workspaceId, identityId }: {workspaceId: string; identityId: string}) {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<WorkSearchResults | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const generation = useRef(0);
  useEffect(() => {
    const clear = () => { generation.current++; setResult(null); setLoading(false); setError(''); };
    clear(); setQuery('');
    window.addEventListener('agentic_company:permissions-refresh', clear);
    window.addEventListener('agentic_company:session-expired', clear);
    return () => {
      generation.current++;
      window.removeEventListener('agentic_company:permissions-refresh', clear);
      window.removeEventListener('agentic_company:session-expired', clear);
    };
  }, [workspaceId, identityId]);
  async function search() {
    const current = ++generation.current;
    const context = readContextVersion();
    setResult(null); setError(''); setLoading(true);
    try {
      const next = await api.workSearch(workspaceId, query.trim());
      if (current === generation.current && context === readContextVersion()) setResult(next);
    } catch {
      if (current === generation.current && context === readContextVersion()) setError('Search unavailable. Check workspace access and retry.');
    } finally { if (current === generation.current) setLoading(false); }
  }
  return <details className="work-inbox-overview">
    <summary>Search work, knowledge and documents</summary>
    <form className="work-inbox-search" onSubmit={event => {event.preventDefault(); void search();}}>
      <input aria-label="Search work, knowledge and documents" type="search" dir="auto" value={query} maxLength={120}
        onChange={event => {generation.current++; setQuery(event.target.value); setResult(null); setLoading(false); setError('');}}/>
      <UiButton type="submit" disabled={loading || !query.trim()}>Search workspace</UiButton>
    </form>
    <p>Bounded results: up to 20 per category. Refine your query if an item is missing. Private conversations are not indexed.</p>
    {loading && <p role="status">Searching…</p>}{error && <p role="alert">{error}</p>}
    {result && <>
      <h3>Tasks</h3>
      {result.tasks.length ? <ul>{result.tasks.map(item => <li key={item.id}><a href={item.mission_id ? taskPath(workspaceId, item.mission_id, item.id) : manualTaskPath(workspaceId, item.id)} dir="auto">{item.title}</a> · {item.state}</li>)}</ul> : <p>No tasks returned.</p>}
      <h3>Knowledge</h3>
      {!result.knowledge_available ? <p role="status">Knowledge search unavailable.</p> : result.knowledge.length ? <ul>{result.knowledge.map(item => <li key={item.source_id+':'+item.revision+':'+item.start}><a href={knowledgeSourcePath(workspaceId, item.source_id, item.revision)} dir="auto">{item.source_title}</a> · Revision {item.revision}<p dir="auto">{item.quote}</p></li>)}</ul> : <p>No knowledge returned.</p>}
      <h3>Delivered documents</h3>
      {result.documents.length ? <ul>{result.documents.map(item => <li key={item.id}><a href={`/api/workspaces/${encodeURIComponent(workspaceId)}/artifacts/${encodeURIComponent(item.artifact_id)}/content`} dir="auto">{item.title}</a> · Revision {item.revision}<p><code>{item.content_sha256}</code></p></li>)}</ul> : <p>No documents returned.</p>}
    </>}
  </details>;
}
