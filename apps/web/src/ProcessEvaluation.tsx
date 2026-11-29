import {useState} from 'react';
import {ActionButton, ActionForm} from './Access';
import {api, type ProcessEvaluation as Evaluation, type ProcessEvaluationMission} from './api';
import {workspacePath} from './routes';

const outcomes = {
    review_needed: 'Failure observed. Review whether to keep the change.',
    insufficient_evidence: 'More evidence needed',
    no_recurrence_observed: 'No recurrence observed in this sample',
    sample_limit_reached: 'Sample limit reached',
    scope_changed: 'Evaluation stopped because the approved scope changed',
};

export default function ProcessEvaluation({workspaceId, projectId, improvementId}: {
    workspaceId:string;projectId:string;improvementId:string;
}) {
    const [data, setData] = useState<Evaluation | null>(null);
    const [missions, setMissions] = useState<ProcessEvaluationMission[]>([]);
    const [missionId, setMissionId] = useState('');
    const [days, setDays] = useState(7);
    const [checks, setChecks] = useState(4);
    const [confirmed, setConfirmed] = useState(false);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const ids = [workspaceId, projectId, improvementId] as const;

    async function refresh() {
        const evaluation = await api.processEvaluation(...ids);
        setData(evaluation);
        setMissions(evaluation.candidates);
    }

    async function perform(action: () => Promise<void>) {
        if (busy) return;
        setBusy(true);
        setError('');
        try { await action(); }
        catch (cause) { setError(cause instanceof Error ? cause.message : 'Evaluation unavailable.'); }
        finally { setBusy(false); }
    }

    async function schedule() {
        const mission = missions.find(item => item.mission_id === missionId);
        if (!mission || !confirmed) return;
        setData(await api.scheduleProcessEvaluation(...ids, {mission_id:mission.mission_id,
            plan_sha256:mission.plan_sha256, interval_days:days, max_checks:checks, confirm:true}));
    }

    const active = data?.schedule;
    return <details onToggle={event => { if (event.currentTarget.open) void perform(refresh); }}>
        <summary>Follow-up evaluation</summary>
        {error && <p role="alert">{error}</p>}
        {busy && <p role="status">Loading evaluation…</p>}
        {data && (active ? <>
            <p><a href={workspacePath(workspaceId, 'missions', active.mission_id)}>Approved follow-up Mission</a></p>
            <p>{active.next_due_at ? `Next check ${new Date(active.next_due_at).toLocaleString()} · ${active.remaining_checks} left` : 'Schedule ended'}</p>
            {data.checks.length > 0 && <ul>{data.checks.map(check => <li key={check.due_at}>
                {new Date(check.due_at).toLocaleDateString()} · {outcomes[check.outcome]}
                {' · '}{check.passed_tasks} passed · {check.failed_tasks} failed
            </li>)}</ul>}
            <button type="button" disabled={busy} onClick={() => void perform(refresh)}>Refresh results</button>
            {active.next_due_at && <ActionButton permission="manage" type="button" disabled={busy} onClick={() => void perform(async () => {
                await api.stopProcessEvaluation(...ids);
                await refresh();
            })}>Stop future checks</ActionButton>}
        </> : missions.length ? <ActionForm permission="manage" onSubmit={event => {
            event.preventDefault(); void perform(schedule);
        }}>
            <label>Follow-up Mission<select required value={missionId} disabled={busy} onChange={event => {
                setMissionId(event.target.value);setConfirmed(false);
            }}><option value="">Choose an approved Mission</option>
                {missions.map(mission => <option key={mission.mission_id} value={mission.mission_id}>{mission.title}</option>)}
            </select></label>
            <label>Days between checks<input type="number" min={1} max={30} required value={days || ''} disabled={busy}
                onChange={event => setDays(Number(event.target.value))}/></label>
            <label>Maximum checks<input type="number" min={1} max={8} required value={checks || ''} disabled={busy}
                onChange={event => setChecks(Number(event.target.value))}/></label>
            <label><input type="checkbox" checked={confirmed} disabled={busy} onChange={event => setConfirmed(event.target.checked)}/>
                This approved plan includes the proposed change
            </label>
            <ActionButton permission="manage" type="submit" disabled={busy || !missionId || !confirmed}>Schedule evaluation</ActionButton>
        </ActionForm> : <p>Approve a follow-up Mission in this Project to track its QA results.</p>)}
    </details>;
}
