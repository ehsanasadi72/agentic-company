import { useRef, useState, type FormEvent } from 'react';
import { ActionButton, ActionForm } from './Access';
import { api, type ExternalOperation, type StoreSite } from './api';
import OperationReviewSurface from './OperationReviewSurface';

const labels = {
    proposed: 'Awaiting review', queued: 'Approved and queued', dispatching: 'Executing',
    verified: 'Verified by readback', blocked: 'Stopped before write', unknown: 'Outcome unknown',
};
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

export default function ProjectExternalOperations({ workspaceId, projectId, archived }: {
    workspaceId:string; projectId:string; archived:boolean;
}) {
    const [operations, setOperations] = useState<ExternalOperation[]>([]);
    const [sites, setSites] = useState<StoreSite[]>([]);
    const [cursor, setCursor] = useState<string|null>(null);
    const [siteCursor, setSiteCursor] = useState<string|null>(null);
    const [environmentId, setEnvironmentId] = useState('');
    const [resourceId, setResourceId] = useState('');
    const [revision, setRevision] = useState('');
    const [label, setLabel] = useState('');
    const [effect,setEffect]=useState<'draft.label.set'|'draft.summary.set'>('draft.label.set');
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const [loaded, setLoaded] = useState(false);
    const pending = useRef<{intent:string; key:string} | null>(null);
    const targets = sites.filter(site => site.status === 'active').flatMap(site => site.environments
        .filter(env => env.kind === 'staging' && env.status === 'active')
        .map(env => ({ ...env, siteName:site.name, siteId:site.id })));
    const target = targets.find(item => item.id === environmentId);

    async function run(operation: () => Promise<void>) {
        if (busy) return;
        setBusy(true);
        setError('');
        try { await operation(); }
        catch (cause) { setError(cause instanceof Error ? cause.message : 'External operations unavailable.'); }
        finally { setBusy(false); }
    }
    async function load() {
        const [page, linked] = await Promise.all([
            api.externalOperations(workspaceId, projectId), api.projectSites(workspaceId, projectId),
        ]);
        setOperations(page.items);
        setSites(linked.items);
        setCursor(page.next_cursor);
        setSiteCursor(linked.next_cursor);
        setLoaded(true);
    }
    async function propose(event: FormEvent) {
        event.preventDefault();
        if (!target || !uuid.test(resourceId) || !label.trim() || !Number.isInteger(Number(revision)) ||
            Number(revision) < 1 || Number(revision) >= 2147483647) return;
        const body = {site_id:target.siteId, environment_id:target.id, expected_environment_version:target.version,
            resource_id:resourceId, expected_revision:Number(revision), label:label.trim(), tool_key:effect};
        const intent = JSON.stringify(body);
        const key = pending.current?.intent === intent ? pending.current.key : crypto.randomUUID();
        pending.current = { intent, key };
        await run(async () => {
            const created = await api.proposeExternalOperation(workspaceId, projectId, { ...body, request_id:key });
            setOperations(rows => [created, ...rows.filter(row => row.id !== created.id)]);
            pending.current = null;
            setLabel('');
        });
    }
    function decide(operation: ExternalOperation, action: 'approve' | 'reconcile') {
        void run(async () => {
            const saved = await api.reviewExternalOperation(workspaceId, projectId, operation, action);
            setOperations(rows => rows.map(row => row.id === saved.id ? saved : row));
        });
    }
    return <details className="project-execution" onToggle={event => {
        if (event.currentTarget.open && !loaded) void run(load);
    }}>
        <summary>External operations</summary>
        {error && <p role="alert">{error}</p>}
        <button type="button" disabled={busy} onClick={() => void run(load)}>Refresh operations</button>
        {!archived && loaded && <ActionForm onSubmit={propose}>
            <label>Staging target <select value={environmentId} onChange={event => setEnvironmentId(event.target.value)} required>
                <option value="">Select linked Staging</option>
                {targets.map(env => <option key={env.id} value={env.id}>{env.siteName} · {env.origin}</option>)}
            </select></label>
            {siteCursor && <button type="button" disabled={busy} onClick={() => void run(async () => {
                const next = await api.projectSites(workspaceId, projectId, siteCursor);
                setSites(rows => [...rows, ...next.items]);
                setSiteCursor(next.next_cursor);
            })}>Load more targets</button>}
            <label>Draft ID <input value={resourceId} maxLength={36} required
                onChange={event => setResourceId(event.target.value)}/></label>
            <label>Current draft revision <input type="number" min={1} max={2147483646} required value={revision}
                onChange={event => setRevision(event.target.value)}/></label>
            <label>Operation <select value={effect} disabled={busy} onChange={event=>{setEffect(event.target.value as typeof effect);setLabel('');pending.current=null;}}><option value="draft.label.set">Set draft label</option><option value="draft.summary.set">Set draft summary</option></select></label>
            <p className="quiet">Summary updates require a separately provisioned Staging target. Neither operation publishes the draft.</p>
            <label>{effect==='draft.summary.set'?'New draft summary':'New draft label'} <input value={label} maxLength={160} required
                onChange={event => setLabel(event.target.value)}/></label>
            <button type="submit" disabled={busy || !target || !uuid.test(resourceId) || !label.trim()}>
                Propose {effect==='draft.summary.set'?'summary':'label'} change
            </button>
        </ActionForm>}
        {loaded && !operations.length && <p>No external operations recorded.</p>}
        {operations.map(operation => <article key={operation.id}>
            <h4>{labels[operation.state]}</h4>
            <p>{operation.origin} · Environment version {operation.environment_version}</p>
            <p>Draft <code>{operation.resource_id}</code> · Expected revision {operation.expected_revision}</p>
            <p>{operation.tool_key==='draft.summary.set'?'New summary':'New label'} <strong dir="auto">{operation.label}</strong></p>
            {operation.error_code && <small>{operation.error_code}</small>}
            {operation.receipt_sha256 && <details>
                <summary>Readback receipt</summary>
                <p>Applied revision {operation.applied_revision} · Observed revision {operation.observed_revision}</p>
                <code>{operation.receipt_sha256}</code>
            </details>}
            {!archived && operation.state === 'proposed' && <OperationReviewSurface workspaceId={workspaceId}
                projectId={projectId} operation={operation} busy={busy} onApprove={()=>decide(operation,'approve')}/>}
            {!archived && operation.state === 'proposed' && <ActionButton permission="review" type="button"
                disabled={busy} onClick={() => decide(operation, 'approve')}>Approve this Staging change</ActionButton>}
            {!archived && operation.state === 'unknown' && !operation.next_check_at && operation.reconcile_attempts < 4 &&
                <ActionButton permission="review" type="button" disabled={busy}
                    onClick={() => decide(operation, 'reconcile')}>Read target again</ActionButton>}
        </article>)}
        {cursor && <button type="button" disabled={busy} onClick={() => void run(async () => {
            const page = await api.externalOperations(workspaceId, projectId, cursor);
            setOperations(rows => [...rows, ...page.items.filter(item => !rows.some(row => row.id === item.id))]);
            setCursor(page.next_cursor);
        })}>Load more operations</button>}
    </details>;
}
