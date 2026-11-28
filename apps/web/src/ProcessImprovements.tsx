import {useState} from 'react';
import {ActionButton, useAccess} from './Access';
import {api, type ProcessImprovement, type ProcessImprovementReview, type Project} from './api';
import {taskPath} from './routes';
import ProcessEvaluation from './ProcessEvaluation';

function Proposal({item, workspaceId}: {item:ProcessImprovement;workspaceId:string}) {
    return <>
        {item.state === 'stale' ? <p>Evidence changed. Review the current Project evidence.</p> : <>
            <p>{item.proposed_change}</p>
            <ul>{item.evidence?.map((record, index) => <li key={record.receipt_run_id}>
                <a href={taskPath(workspaceId, record.mission_id, record.task_id)}>Task {index + 1} · Agent report and QA receipt</a>
            </li>)}</ul>
        </>}
    </>;
}

export default function ProcessImprovements({workspaceId}: {workspaceId:string}) {
    const access = useAccess();
    const [projects, setProjects] = useState<Project[]>([]);
    const [cursor, setCursor] = useState<string | null>(null);
    const [projectId, setProjectId] = useState('');
    const [result, setResult] = useState<ProcessImprovementReview | null>(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');

    async function perform(action: () => Promise<void>) {
        setBusy(true);
        setError('');
        try { await action(); }
        catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not load Process improvements.'); }
        finally { setBusy(false); }
    }

    async function loadProjects(after?: string) {
        const data = await api.projects(workspaceId, after);
        setProjects(previous => after ? [...previous, ...data.items.filter(item => !previous.some(p => p.id === item.id))] : data.items);
        setCursor(data.next_cursor);
    }

    async function inspect(id: string) {
        setProjectId(id);
        setResult(null);
        if (id) setResult(await api.processImprovements(workspaceId, id));
    }

    if (!access?.manage) return null;
    const newSuggestions = result?.suggestions.filter(item =>
        !result.proposals.some(proposal => proposal.evidence_sha256 === item.evidence_sha256));
    return <details className="review-inbox" onToggle={event => {
        if (event.currentTarget.open && !projects.length && !busy) void perform(() => loadProjects());
    }}>
        <summary>Process improvements</summary>
        <label>Review a Project<select value={projectId} disabled={busy} onChange={event => {
            const id = event.target.value;
            void perform(() => inspect(id));
        }}>
            <option value="">Select a Project</option>
            {projects.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
        </select></label>
        {cursor && <button type="button" disabled={busy} onClick={() => void perform(() => loadProjects(cursor))}>More projects</button>}
        {projectId && <button type="button" disabled={busy} onClick={() => void perform(() => inspect(projectId))}>Refresh evidence</button>}
        {error && <p role="alert">{error}</p>}
        {busy && <p role="status">Checking Project evidence…</p>}
        {result && <>
            {!newSuggestions?.length && !result.proposals.length && <p>No recurring functional QA failures with Agent reports in the last 30 days.</p>}
            {newSuggestions?.map(item => <article key={item.evidence_sha256}>
                <h3>Suggested change for future plans</h3>
                <Proposal item={item} workspaceId={workspaceId}/>
                <ActionButton permission="manage" type="button" disabled={busy} onClick={() => void perform(async () => {
                    await api.saveProcessImprovement(workspaceId, projectId, item.evidence_sha256);
                    await inspect(projectId);
                })}>Save proposal</ActionButton>
            </article>)}
            {result.proposals.map(item => <article key={item.id}>
                <h3>Proposal · Revision {item.version}</h3><Proposal item={item} workspaceId={workspaceId}/>
                {item.id && item.state === 'proposed' && <ProcessEvaluation workspaceId={workspaceId}
                    projectId={projectId} improvementId={item.id}/>}
            </article>)}
        </>}
    </details>;
}
