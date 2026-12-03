import { useEffect, useRef, useState } from 'react';
import { api, type WorkSearchResults } from './api';
import { knowledgeSourcePath, manualTaskPath, taskPath, workspacePath } from './routes';
import { readContextVersion } from './pendingReads';
import { UiButton } from './ui/Primitives';

type Cursors = {tasks_after?:string;documents_after?:string;knowledge_after?:string};
export default function WorkSearch({ workspaceId, identityId }: {workspaceId: string; identityId: string}) {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<WorkSearchResults | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [cursors,setCursors] = useState<Cursors>({});
  const generation = useRef(0);
  useEffect(() => {
    const clear = () => { generation.current++; setResult(null); setLoading(false); setError(''); setCursors({}); };
    clear(); setQuery('');
    window.addEventListener('agentic_company:permissions-refresh', clear);
    window.addEventListener('agentic_company:session-expired', clear);
    return () => {
      generation.current++;
      window.removeEventListener('agentic_company:permissions-refresh', clear);
      window.removeEventListener('agentic_company:session-expired', clear);
    };
  }, [workspaceId, identityId]);
  async function search(nextCursors:Cursors={}) {
    const current = ++generation.current;
    const context = readContextVersion();
    setResult(null); setError(''); setLoading(true);
    try {
      const next = await api.workSearch(workspaceId, query.trim(), nextCursors);
      if (current === generation.current && context === readContextVersion()) {setResult(next);setCursors(nextCursors);}
    } catch {
      if (current === generation.current && context === readContextVersion()) {
        setError('Search or page unavailable. Check workspace access, then start a fresh query.');
        setCursors({});
      }
    } finally { if (current === generation.current) setLoading(false); }
  }
  return <details className="work-inbox-overview">
    <summary>Search work, knowledge and documents</summary>
    <form className="work-inbox-search" onSubmit={event => {event.preventDefault(); void search();}}>
      <input aria-label="Search work, knowledge and documents" type="search" dir="auto" value={query} maxLength={120}
        onChange={event => {generation.current++; setQuery(event.target.value); setResult(null); setLoading(false); setError('');setCursors({});}}/>
      <UiButton type="submit" disabled={loading || !query.trim()}>Search workspace</UiButton>
    </form>
    <p>Up to 20 authorized results per category per page. Knowledge pages show current ranked matches within the bounded index, not global totals or a frozen snapshot. Private conversations are not indexed.</p>
    {loading && <p role="status">Searching…</p>}{error && <p role="alert">{error}</p>}
    {result && <>
      <h3>Tasks</h3>
      {result.tasks.length ? <ul>{result.tasks.map(item => <li key={item.id}><a href={item.mission_id ? taskPath(workspaceId, item.mission_id, item.id) : manualTaskPath(workspaceId, item.id)} dir="auto">{item.title}</a> · {item.state}</li>)}</ul> : <p>No tasks returned.</p>}
      {result.task_partial&&<p role="status">Task candidate bound reached. Refine the query for additional results.</p>}
      {cursors.tasks_after&&<UiButton onClick={()=>void search({...cursors,tasks_after:undefined})}>First task page</UiButton>}
      {result.task_next_cursor&&<UiButton onClick={()=>void search({...cursors,tasks_after:result.task_next_cursor!})}>Next task page</UiButton>}
      <h3>Knowledge</h3>
      {!result.knowledge_available ? <p role="status">Knowledge search unavailable.</p> : result.knowledge.length ? <ul>{result.knowledge.map(item => <li key={item.source_id+':'+item.revision+':'+item.start}><a href={knowledgeSourcePath(workspaceId, item.source_id, item.revision)} dir="auto">{item.source_title}</a> · Revision {item.revision}<p dir="auto">{item.quote}</p></li>)}</ul> : <p>No knowledge returned.</p>}
      {cursors.knowledge_after&&<UiButton onClick={()=>void search({...cursors,knowledge_after:undefined})}>First knowledge page</UiButton>}
      {result.knowledge_next_cursor&&<UiButton onClick={()=>void search({...cursors,knowledge_after:result.knowledge_next_cursor!})}>Next knowledge page</UiButton>}
      <h3>Delivered documents</h3>
      {result.documents.length ? <ul>{result.documents.map(item => <li key={item.id}><a href={(item.task_id?taskPath(workspaceId,item.mission_id,item.task_id):workspacePath(workspaceId,'missions',item.mission_id))+'?'+new URLSearchParams({document:item.id})+'#documents-'+(item.task_id??item.mission_id)} dir="auto">{item.title}</a> · Revision {item.revision}<p><code>{item.content_sha256}</code></p></li>)}</ul> : <p>No documents returned.</p>}
      {result.document_partial&&<p role="status">Document candidate bound reached. Refine the query for additional results.</p>}
      {cursors.documents_after&&<UiButton onClick={()=>void search({...cursors,documents_after:undefined})}>First document page</UiButton>}
      {result.document_next_cursor&&<UiButton onClick={()=>void search({...cursors,documents_after:result.document_next_cursor!})}>Next document page</UiButton>}
    </>}
  </details>;
}
