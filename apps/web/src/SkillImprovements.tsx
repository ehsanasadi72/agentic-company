import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { ActionButton, useAccess } from './Access';
import { api, type ConversationTurn, type OrgAgent, type SkillImprovement, type SkillImprovementSummary, type SkillSummary } from './api';
import { AssistantQuote } from './AssistantFlow';
import CodeDiff from './CodeDiff';
import { conversationPath, skillImprovementPath, taskPath, workspacePath } from './routes';
import './SkillImprovements.css';

type Navigate = (path: string) => void;

function message(error: unknown) {
    return error instanceof Error ? error.message : 'The request could not be saved.';
}

export function SkillImprovementDraft({workspaceId, missionId, taskId, feedbackVersion, navigate}: {
    workspaceId: string; missionId: string; taskId: string; feedbackVersion: number; navigate: Navigate;
}) {
    const access = useAccess();
    const skillField = useId();
    const [open, setOpen] = useState(false);
    const [skills, setSkills] = useState<SkillSummary[] | null>(null);
    const [slug, setSlug] = useState('');
    const [summary, setSummary] = useState('');
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const request = useRef<{input: string; id: string} | null>(null);
    useEffect(() => {
        if (!open || !access?.manage) return;
        let active = true;
        void api.skills(workspaceId).then(items => {
            if (active) setSkills(items.filter(skill => skill.active));
        }).catch(error => { if (active) setError(message(error)); });
        return () => { active = false; };
    }, [workspaceId, open, access?.manage]);

    if (!access?.manage) return null;

    async function submit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!slug || summary.trim().length < 15 || busy) return;
        const input = JSON.stringify([slug, summary.trim()]);
        if (request.current?.input !== input) request.current = {input, id: crypto.randomUUID()};
        setError('');
        setBusy(true);
        try {
            const item = await api.proposeSkillImprovement(workspaceId, {
                request_id: request.current.id, mission_id: missionId, task_id: taskId,
                feedback_version: feedbackVersion, slug, shared_summary: summary.trim(),
            });
            navigate(skillImprovementPath(workspaceId, item.id));
        } catch (error) {
            setError(message(error));
        } finally {
            setBusy(false);
        }
    }

    return <div className="skill-improvement-draft">
        <ActionButton permission="manage" type="button" aria-expanded={open} onClick={() => setOpen(value => !value)}>
            {open ? 'Close improvement draft' : 'Improve a Skill from this review'}
        </ActionButton>
        {open && <form onSubmit={event => void submit(event)}>
            <div>
                <label htmlFor={skillField}>Active Skill</label>
                <select id={skillField} required value={slug} onChange={event => setSlug(event.target.value)} disabled={busy}>
                    <option value="">Choose a Skill</option>
                    {skills?.map(skill => <option key={skill.slug} value={skill.slug}>{skill.slug}</option>)}
                </select>
            </div>
            {skills?.length === 0 && <p role="status">Activate a Skill in Team before proposing a revision.</p>}
            <label>Shareable feedback summary
                <textarea required dir="auto" rows={3} minLength={15} maxLength={800} value={summary}
                    placeholder="Describe the change the Skill should make in similar tasks."
                    onChange={event => setSummary(event.target.value)} disabled={busy}/>
            </label>
            <small>This comparison covers visual intake. Share a summary of the feedback and keep private details in the Task review.</small>
            {error && <p role="alert">{error}</p>}
            <ActionButton permission="manage" type="submit" disabled={busy || !slug || summary.trim().length < 15}>
                {busy ? 'Opening review…' : 'Prepare proposal request'}
            </ActionButton>
        </form>}
    </div>;
}

const reviewStatus: Record<SkillImprovement['state'], string> = {
    source_changed: 'The source review or its access changed.',
    skill_changed: 'The active Skill changed. Start a proposal against the current version.',
    no_proposal: 'The recorded response did not contain a valid change.',
    awaiting_proposal: 'Waiting for a proposal',
    proposed: 'Ready to compare',
    evaluating: 'Comparing the two versions',
    proposal_changed: 'The evaluated proposal changed. Activation is unavailable.',
    evaluation_inconclusive: 'The comparison did not establish improvement on every required case.',
    ready: 'Ready for approval',
    applied: 'Revision activated',
};

const outcomeNames: Record<string, string> = {
    inspect_and_propose: 'Inspect and propose',
    clarify_target: 'Clarify target',
    answer_with_citation:'Answer with citation',request_evidence:'Request evidence',
    report_conflict:'Report conflict',seek_approval:'Seek approval',
};

function ImprovementRun({workspaceId, label, turn, outputTokens, refresh}: {
    workspaceId: string; label: string; turn: ConversationTurn; outputTokens?: number; refresh: () => void;
}) {
    if (turn.state === 'blocked' && turn.run_id === null) {
        return <AssistantQuote workspaceId={workspaceId} turn={turn} label={label} outputTokens={outputTokens} onStarted={refresh}/>;
    }
    return <p className="quiet">{label} · {turn.state === 'unknown' ? 'Outcome unknown' : turn.state}
        {' · '}<a href={conversationPath(workspaceId, turn.conversation_id)}>Open run</a>
    </p>;
}

function ImprovementDetail({workspaceId, improvementId}: {workspaceId: string; improvementId: string}) {
    const [item, setItem] = useState<SkillImprovement | null>(null);
    const [agents, setAgents] = useState<OrgAgent[]>([]);
    const [evaluator, setEvaluator] = useState('');
    const [suites,setSuites]=useState<Awaited<ReturnType<typeof api.skillEvaluationSuites>>['items']>([]);
    const [suiteId,setSuiteId]=useState('');
    const suite=suites.find(value=>value.suite_id===suiteId);
    const [approvedHash, setApprovedHash] = useState('');
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const [revision, setRevision] = useState(0);
    const refresh = () => setRevision(value => value + 1);

    useEffect(() => {
        let active = true;
        setError('');
        void api.skillImprovement(workspaceId, improvementId)
            .then(detail => { if (active) setItem(detail); })
            .catch(error => { if (active) { setItem(null); setError(message(error)); } });
        return () => { active = false; };
    }, [workspaceId, improvementId, revision]);
    useEffect(() => {
        if (item?.state !== 'proposed') return;
        let active = true;
        void Promise.all([api.orgAgents(workspaceId),api.skillEvaluationSuites(workspaceId)]).then(([rows,page]) => {
            if (active) {setAgents(rows.filter(agent => agent.enabled && agent.id !== item.proposer_id));
                setSuites(page.items);setSuiteId(old=>page.items.some(value=>value.suite_id===old)?old:page.items[0]?.suite_id??'');}
        }).catch(error => { if (active) {setSuites([]);setError(message(error));} });
        return () => { active = false; };
    }, [workspaceId, item?.state, item?.proposer_id]);
    const hasQueuedRun = [item?.proposal_turn, item?.evaluation?.baseline.turn, item?.evaluation?.candidate.turn]
        .some(turn => turn?.state === 'queued');
    useEffect(() => {
        if (!hasQueuedRun) return;
        let attempts = 0;
        const timer = window.setInterval(() => {
            if (!document.hidden && ++attempts <= 20) setRevision(value => value + 1);
            if (attempts >= 20) window.clearInterval(timer);
        }, 2500);
        return () => window.clearInterval(timer);
    }, [hasQueuedRun]);

    async function record(action: () => Promise<unknown>) {
        if (busy) return;
        setError('');
        setBusy(true);
        try {
            await action();
            refresh();
        } catch (error) {
            setError(message(error));
        } finally {
            setBusy(false);
        }
    }

    if (!item) return <>{error ? <p role="alert">{error} <button onClick={refresh}>Retry</button></p>
        : <p role="status">Loading improvement…</p>}</>;

    const reviewHash = item.review_sha256;
    const candidateHash = item.candidate_sha256;
    return <article className="skill-improvement-detail">
        <div className="skill-improvement-heading">
            <div><h3>{item.slug}</h3><p role="status">{reviewStatus[item.state]}</p></div>
            <button type="button" onClick={refresh} disabled={busy}>Refresh status</button>
        </div>
        {item.mission_id && item.task_id && <p>
            <a href={taskPath(workspaceId, item.mission_id, item.task_id)}>Task review v{item.feedback_version}</a>
            {' · '}Skill version {item.base_version}
        </p>}
        {error && <p role="alert">{error}</p>}
        {item.state === 'awaiting_proposal' && item.proposal_turn &&
            <ImprovementRun workspaceId={workspaceId} turn={item.proposal_turn} label="Improvement proposal" outputTokens={1200} refresh={refresh}/>}
        {item.before !== undefined && item.after !== undefined && <>
            <p dir="auto">{item.reason}</p>
            <details open={item.state === 'ready' || item.state === 'proposed'}>
                <summary>Compare instructions</summary>
                <CodeDiff original={item.before} replacement={item.after}/>
            </details>
        </>}
        {item.state === 'proposed' && candidateHash && <div className="skill-improvement-actions">
            <label>Evaluation Agent
                <select value={evaluator} onChange={event => setEvaluator(event.target.value)} disabled={busy}>
                    <option value="">Choose a different enabled Agent</option>
                    {agents.map(agent => <option key={agent.id} value={agent.id}>{agent.name}</option>)}
                </select>
            </label>
            <label>Evaluation suite<select value={suiteId} disabled={busy} onChange={event=>setSuiteId(event.target.value)}>
                <option value="">Choose exact suite</option>{suites.map(value=><option key={value.suite_id} value={value.suite_id}>{value.suite_id}</option>)}
            </select></label>
            {suite&&<details><summary>Suite rubric and exact digest</summary><code>{suite.sha256}</code>
                {suite.cases.map(value=><p key={value.id}>{value.scenario} · expected: {outcomeNames[value.expected]??value.expected}</p>)}
            </details>}
            <ActionButton permission="manage" disabled={busy || !evaluator || !suite}
                onClick={() => void record(() => api.evaluateSkillImprovement(workspaceId, item.id, evaluator, candidateHash,suite))}>
                Prepare comparisons
            </ActionButton>
        </div>}
        {item.evaluation && <div className="skill-comparison">
            <details>
                <summary>Evaluation scenarios</summary>
                <p>{item.evaluation.policy??'visual-intake-v1'} · {item.evaluation.suite_sha256??'legacy receipt'}</p>
                {Object.entries(item.evaluation.scenarios).map(([id,scenario])=><p key={id}>{scenario}</p>)}
            </details>
            {(['baseline', 'candidate'] as const).map(key => {
                const comparison = item.evaluation![key];
                const title = key === 'baseline' ? 'Current version' : 'Proposed version';
                return <section key={comparison.turn.id}>
                    <h4>{title}</h4>
                    <ImprovementRun workspaceId={workspaceId} turn={comparison.turn} label={title + ' evaluation'} refresh={refresh}/>
                    {comparison.outcomes && <dl>
                        {Object.entries(comparison.outcomes).map(([id,outcome])=><div key={id}><dt>{id.replaceAll('_',' ')}</dt>
                            <dd>{outcomeNames[outcome]??outcome}{comparison.checks?.[id]===false?' · failed':comparison.checks?.[id]===true?' · passed':''}</dd></div>)}
                        <div><dt>Cases passed</dt><dd>{comparison.score} of {item.evaluation?.case_count??2}</dd></div>
                    </dl>}
                </section>;
            })}
        </div>}
        {item.state === 'ready' && reviewHash && <div className="skill-improvement-actions">
            <label><input type="checkbox" checked={approvedHash === reviewHash} disabled={busy}
                onChange={event => setApprovedHash(event.target.checked ? reviewHash : '')}/>
                {' '}Share these instructions with the Workspace and activate this version
            </label>
            <ActionButton permission="manage" disabled={busy || approvedHash !== reviewHash}
                onClick={() => void record(() => api.applySkillImprovement(workspaceId, item.id, reviewHash))}>
                Activate Skill revision
            </ActionButton>
        </div>}
        {item.state === 'applied' && <p>Revision recorded. <a href={workspacePath(workspaceId, 'team')}>View Skills and restore an earlier version</a></p>}
    </article>;
}

export default function SkillImprovements({workspaceId, improvementId, navigate}: {
    workspaceId: string; improvementId?: string; navigate: Navigate;
}) {
    const access = useAccess();
    const [list, setList] = useState<SkillImprovementSummary[]>([]);
    const [offset, setOffset] = useState(0);
    const [more, setMore] = useState(false);
    const [error, setError] = useState('');
    useEffect(() => {
        if (!access?.manage || improvementId) return;
        let active = true;
        setError('');
        void api.skillImprovements(workspaceId, offset).then(page => {
            if (active) { setList(page.items); setMore(page.has_more); }
        }).catch(error => { if (active) { setList([]); setError(message(error)); } });
        return () => { active = false; };
    }, [workspaceId, improvementId, offset, access?.manage]);

    if (!access?.manage) return improvementId && access ? <p role="alert">Workspace administrator access is required.</p> : null;
    return <section className="review-inbox skill-improvements" aria-label="Skill improvements">
        <h2>Skill improvements</h2>
        {improvementId ? <>
            <button type="button" onClick={() => navigate(workspacePath(workspaceId, 'reviews'))}>All reviews</button>
            <ImprovementDetail key={improvementId} workspaceId={workspaceId} improvementId={improvementId}/>
        </> : <>
            {error && <p role="alert">{error}</p>}
            {list.length ? <ul>{list.map(item => {
                const path = skillImprovementPath(workspaceId, item.id);
                return <li key={item.id}><a href={path} onClick={event => {
                    if (!event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
                        event.preventDefault(); navigate(path);
                    }
                }}>{item.slug} · {item.applied ? 'Activated' : 'Open proposal'}</a></li>;
            })}</ul> : !error && <p>Start an improvement from recorded feedback on a Mission Task.</p>}
            {(offset > 0 || more) && <div className="review-pages">
                <button type="button" disabled={offset === 0} onClick={() => setOffset(value => value - 20)}>Previous</button>
                <button type="button" disabled={!more} onClick={() => setOffset(value => value + 20)}>Next</button>
            </div>}
        </>}
    </section>;
}
