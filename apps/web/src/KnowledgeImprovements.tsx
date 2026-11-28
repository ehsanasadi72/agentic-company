import {useId, useRef, useState} from 'react';
import {ActionButton, ActionForm} from './Access';
import {api, type KnowledgeHit, type KnowledgeImprovement, type KnowledgeImprovementProof,
    type KnowledgeImprovementReceipt, type KnowledgeSource} from './api';

const stateLabel = {
    ready: 'Ready to publish',
    stale: 'Source or evidence changed. Create a new proposal.',
    conflicting: 'Conflicting evidence must be resolved before publishing.',
    applied: 'Published',
    reverted: 'Reverted',
};

export default function KnowledgeImprovements({workspaceId, source, onPublished}: {
    workspaceId: string;
    source: KnowledgeSource;
    onPublished: (revision: number) => Promise<void>;
}) {
    const fieldId = useId();
    const requestId = useRef(crypto.randomUUID());
    const [records, setRecords] = useState<KnowledgeImprovementReceipt[]>([]);
    const [hasMore, setHasMore] = useState(false);
    const [review, setReview] = useState<KnowledgeImprovement | null>(null);
    const [creating, setCreating] = useState(false);
    const [text, setText] = useState(source.content ?? '');
    const [reason, setReason] = useState('');
    const [query, setQuery] = useState('');
    const [hits, setHits] = useState<KnowledgeHit[] | null>(null);
    const [proofs, setProofs] = useState<(KnowledgeImprovementProof & {source_title:string})[]>([]);
    const [busy, setBusy] = useState(false);
    const [confirmed, setConfirmed] = useState(false);
    const [error, setError] = useState('');

    async function perform(action: () => Promise<void>) {
        if (busy) return;
        setBusy(true);
        setError('');
        try { await action(); }
        catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not complete this action.'); }
        finally { setBusy(false); }
    }

    async function load(offset = 0) {
        const page = await api.knowledgeImprovements(workspaceId, source.id, offset);
        setRecords(previous => offset ? [...previous, ...page.items] : page.items);
        setHasMore(page.has_more);
    }

    async function open(id: string) {
        setConfirmed(false);
        setReview(null);
        setReview(await api.knowledgeImprovement(workspaceId, source.id, id));
    }

    function addProof(hit: KnowledgeHit, stance: KnowledgeImprovementProof['stance']) {
        const {source_id, source_title, revision, content_sha256, quote, start, end} = hit;
        requestId.current = crypto.randomUUID();
        setProofs(previous => [...previous, {source_id, source_title, revision, content_sha256, quote, start, end, stance}]);
    }

    async function propose() {
        const proposal = await api.proposeKnowledgeImprovement(workspaceId, source.id, {
            request_id: requestId.current, expected_version: source.version, expected_revision: source.current_revision,
            content: text, reason, evidence: proofs.map(({source_title: _title, ...proof}) => proof),
        });
        setCreating(false);
        setProofs([]);
        setHits(null);
        setText(source.content ?? '');
        setReason('');
        requestId.current = crypto.randomUUID();
        await load();
        await open(proposal.id);
    }

    async function decide(action: 'apply' | 'revert') {
        if (!review || !confirmed) return;
        const receipt = await api.decideKnowledgeImprovement(workspaceId, source.id, review.id, action, review.review_sha256);
        const revision = action === 'apply' ? receipt.applied_revision : receipt.reverted_revision;
        if (revision !== null) await onPublished(revision);
    }

    const canRevert = review?.state === 'applied' && review.applied_revision === source.current_revision;
    return <details onToggle={event => { if (event.currentTarget.open) void perform(() => load()); }}>
        <summary>Reviewed updates</summary>
        {error && <p role="alert">{error}</p>}
        <ActionButton type="button" disabled={busy} onClick={() => setCreating(!creating)}>
            {creating ? 'Close draft' : 'Draft an update'}
        </ActionButton>
        {records.length > 0 && <ul aria-label="Saved proposals">
            {records.map(item => <li key={item.id}><button type="button" disabled={busy}
                aria-pressed={review?.id === item.id} onClick={() => void perform(() => open(item.id))}>
                Revision {item.base_revision} · {new Date(item.created_at).toLocaleString()}
                {item.reverted_revision ? ' · Reverted' : item.applied_revision ? ' · Published' : ' · Draft'}
            </button></li>)}
        </ul>}
        {hasMore && <button type="button" disabled={busy} onClick={() => void perform(() => load(records.length))}>More proposals</button>}
        {creating && <>
            <ActionForm onSubmit={event => { event.preventDefault(); void perform(async () => {
                setHits(null);
                const found = await api.searchKnowledge(workspaceId, query.trim(), source.visibility === 'workspace');
                setHits(found.items.filter(hit => hit.source_id !== source.id));
            }); }}>
                <label>Find a supporting or conflicting quote<input required value={query} maxLength={120}
                    dir="auto" disabled={busy} onChange={event => setQuery(event.target.value)}/></label>
                <button type="submit" disabled={busy || !query.trim()}>Search sources</button>
            </ActionForm>
            {hits && (hits.length ? <ul aria-label="Evidence search results">
                {hits.map(hit => <li key={`${hit.source_id}-${hit.start}`}>
                    <span dir="auto">{hit.source_title} · Revision {hit.revision}</span>
                    <blockquote dir="auto">{hit.quote}</blockquote>
                    <ActionButton type="button" disabled={busy || proofs.length >= 4} onClick={() => addProof(hit, 'supports')}>Add support</ActionButton>
                    <ActionButton type="button" disabled={busy || proofs.length >= 4} onClick={() => addProof(hit, 'conflicts')}>Add conflict</ActionButton>
                </li>)}
            </ul> : <p>No matching evidence in other sources.</p>)}
            {proofs.length > 0 && <ul aria-label="Selected evidence">
                {proofs.map((proof, index) => <li key={`${proof.source_id}-${index}`}>
                    <span dir="auto">{proof.source_title} · {proof.stance} · {proof.quote}</span>
                    <ActionButton type="button" disabled={busy} onClick={() => {
                        requestId.current = crypto.randomUUID();
                        setProofs(previous => previous.filter((_, i) => i !== index));
                    }}>Remove quote</ActionButton>
                </li>)}
            </ul>}
            <ActionForm onSubmit={event => { event.preventDefault(); void perform(propose); }}>
                <label htmlFor={`${fieldId}-text`}>Proposed text</label>
                <textarea id={`${fieldId}-text`} required maxLength={60000} dir="auto" disabled={busy} value={text}
                    onChange={event => { requestId.current = crypto.randomUUID(); setText(event.target.value); }}/>
                <label htmlFor={`${fieldId}-reason`}>Reason for the update</label>
                <textarea id={`${fieldId}-reason`} required maxLength={800} dir="auto" disabled={busy} value={reason}
                    onChange={event => { requestId.current = crypto.randomUUID(); setReason(event.target.value); }}/>
                <ActionButton type="submit" disabled={busy || text === source.content || !proofs.some(proof => proof.stance === 'supports')}>
                    Save for review
                </ActionButton>
            </ActionForm>
        </>}
        {review && <section aria-label="Knowledge proposal review">
            <p role="status">{stateLabel[review.state]}</p>
            {review.reason && <p dir="auto">{review.reason}</p>}
            {review.evidence?.map((proof, index) => <blockquote key={index} dir="auto">
                <strong>{proof.source_title} · Revision {proof.revision} · {proof.stance}</strong><p>{proof.quote}</p>
            </blockquote>)}
            {review.before !== undefined && <details><summary>Original text</summary><pre className="knowledge-source-text" dir="auto">{review.before}</pre></details>}
            {review.after !== undefined && <details open><summary>Proposed text</summary><pre className="knowledge-source-text" dir="auto">{review.after}</pre></details>}
            {(review.state === 'ready' || canRevert) && <>
                <label><input type="checkbox" checked={confirmed} disabled={busy} onChange={event => setConfirmed(event.target.checked)}/>
                    {canRevert ? 'Restore the original text in a new revision' : 'Publish this reviewed text as a new revision'}
                </label>
                <ActionButton type="button" disabled={busy || !confirmed}
                    onClick={() => void perform(() => decide(canRevert ? 'revert' : 'apply'))}>
                    {canRevert ? 'Revert update' : 'Publish revision'}
                </ActionButton>
            </>}
        </section>}
    </details>;
}
