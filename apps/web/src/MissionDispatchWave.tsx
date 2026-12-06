import { useEffect, useRef, useState } from 'react';
import { ActionButton, useAccess } from './Access';
import { api, type MissionTask, type OrgAgent, type ReviewedDispatchWave, type ReviewedDispatchWaveResult } from './api';
import { readContextVersion } from './pendingReads';

type Draft = {
  task: MissionTask;
  owner: string;
  specialist: string;
};

function capabilities(text: string): string[] | null {
  const values = text.split(',').map(value => value.trim().toLowerCase());
  return values.length >= 1 && values.length <= 5 && new Set(values).size === values.length &&
    values.every(value => /^[a-z][a-z0-9_.:-]{1,59}$/.test(value)) ? values.sort() : null;
}

function identity(task: MissionTask) {
  return JSON.stringify([task.id, task.workspace_id, task.mission_id, task.version,
    task.plan_sha256, task.contract_revision ?? null, task.contract_sha256 ?? null,
    task.required_capabilities, task.owner_agent_id]);
}

type Props = {
  workspaceId: string; missionId: string; tasks: MissionTask[]; agents: OrgAgent[];
  busy: boolean; onAct: (action: () => Promise<unknown>) => Promise<void>;
};

export default function MissionDispatchWave({workspaceId, missionId, tasks, agents, busy, onAct}: Props) {
  const access = useAccess();
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [receipt, setReceipt] = useState<ReviewedDispatchWaveResult | null>(null);
  const epoch = useRef(0);
  const submitting = useRef(false);
  useEffect(() => {
    const invalidate = () => {
      epoch.current++;
      setDrafts([]);
      setReceipt(null);
    };
    window.addEventListener('agentic_company:permissions-refresh', invalidate);
    window.addEventListener('agentic_company:session-expired', invalidate);
    return () => {
      epoch.current++;
      window.removeEventListener('agentic_company:permissions-refresh', invalidate);
      window.removeEventListener('agentic_company:session-expired', invalidate);
    };
  }, []);
  const candidates = tasks.filter(task => task.workspace_id === workspaceId &&
    task.mission_id === missionId && task.local_wave_candidate === true);
  const pinned = drafts[0]?.task;
  const stale = drafts.some(draft => !candidates.some(current => identity(current) === identity(draft.task)));
  const mismatchedScope = !!pinned && drafts.some(({task}) =>
    task.plan_sha256 !== pinned.plan_sha256 ||
    (task.contract_revision ?? null) !== (pinned.contract_revision ?? null) ||
    (task.contract_sha256 ?? null) !== (pinned.contract_sha256 ?? null));
  const parsed = drafts.map(draft => ({
    task_id: draft.task.id, expected_version: draft.task.version,
    owner_capabilities: capabilities(draft.owner),
    specialist_capabilities: capabilities(draft.specialist),
  }));
  const ready = !!pinned && /^[0-9a-f]{64}$/.test(pinned.plan_sha256) &&
    drafts.length <= 2 && !stale && !mismatchedScope &&
    parsed.every((item, index) => item.owner_capabilities !== null &&
      item.specialist_capabilities !== null &&
      drafts[index].task.required_capabilities.every(cap => item.owner_capabilities?.includes(cap)));
  function selectTask(task: MissionTask) {
    setReceipt(null);
    setDrafts(previous => {
      if (previous.some(draft => draft.task.id === task.id))
        return previous.filter(draft => draft.task.id !== task.id);
      if (previous.length >= 2) return previous;
      const owner = agents.find(agent => agent.id === task.owner_agent_id);
      return [...previous, {task, owner: task.required_capabilities.join(', ') ||
        owner?.capabilities[0] || '', specialist: 'research'}];
    });
  }

  async function submit() {
    if (!ready || !pinned || busy || submitting.current || access?.mode !== 'local' || !access.edit) return;
    if (parsed.some(item => !item.owner_capabilities || !item.specialist_capabilities)) return;
    const body: ReviewedDispatchWave = {
      confirm: true, expected_plan_sha256: pinned.plan_sha256,
      expected_contract_revision: pinned.contract_revision ?? null,
      expected_contract_sha256: pinned.contract_sha256 ?? null,
      tasks: parsed.map(item => ({
        task_id: item.task_id, expected_version: item.expected_version,
        owner_capabilities: item.owner_capabilities!, specialist_capabilities: item.specialist_capabilities!,
      })),
    };
    const ticket = epoch.current;
    const context = readContextVersion();
    submitting.current = true;
    try {
      await onAct(async () => {
        const result = await api.taskDispatchWave(workspaceId, missionId, body);
        if (ticket !== epoch.current || context !== readContextVersion() ||
            result.workspace_id !== workspaceId || result.mission_id !== missionId ||
            result.plan_sha256 !== body.expected_plan_sha256) return;
        setReceipt(result);
        setDrafts([]);
      });
    } finally { submitting.current = false; }
  }

  if (!access?.edit || access.mode !== 'local' || (!candidates.length && !drafts.length && !receipt)) return null;
  return <section className="mission-wave" aria-label="Reviewed advisory dispatch wave">
    <h4>Queue an advisory wave</h4>
    <p>Choose one or two ready Tasks. Review the exact version and required Agent capabilities.
      The dispatcher permits at most two active advisory Runs per Mission. No code, QA, release or spending approval is granted here.</p>
    <fieldset disabled={busy} className="mission-wave-selection">
      <legend>Task selection ({drafts.length}/2)</legend>
      {candidates.map(task => {
        const checked = drafts.some(draft => draft.task.id === task.id);
        return <label className="mission-wave-check" key={task.id}>
          <input type="checkbox" checked={checked} disabled={!checked && drafts.length >= 2}
            onChange={() => selectTask(task)}/>
          <span dir="auto">{task.title} · version {task.version}</span>
        </label>;
      })}
    </fieldset>
    {drafts.map(draft => <fieldset disabled={busy} className="mission-wave-task" key={draft.task.id}>
      <legend dir="auto">{draft.task.title} · version {draft.task.version}</legend>
      <label>Owner capabilities <input maxLength={300} value={draft.owner}
        onChange={event => setDrafts(previous => previous.map(item =>
          item.task.id === draft.task.id ? {...item, owner: event.target.value} : item))}/></label>
      <label>Specialist capabilities <input maxLength={300} value={draft.specialist}
        onChange={event => setDrafts(previous => previous.map(item =>
          item.task.id === draft.task.id ? {...item, specialist: event.target.value} : item))}/></label>
    </fieldset>)}
    {pinned && <p>Approved plan: <code dir="ltr">{pinned.plan_sha256}</code>
      {pinned.contract_revision != null && <> · Contract revision {pinned.contract_revision}</>}</p>}
    {(stale || mismatchedScope) && <p role="alert">The selected Task scope changed. Clear the selection and review the current Tasks.</p>}
    <div className="mission-task-actions">
      <ActionButton type="button" disabled={busy || !ready} onClick={() => void submit()}>Queue reviewed wave</ActionButton>
      <button type="button" disabled={busy || !drafts.length} onClick={() => setDrafts([])}>Clear selection</button>
    </div>
    {receipt && <div role="status" className="mission-task-status">
      <p>Recorded {receipt.dispatches.length} advisory dispatch intents. These are queue receipts, not completed Tasks.</p>
      <ul>{receipt.dispatches.map(row => <li key={row.task_id}>
        <span dir="auto">{tasks.find(task => task.id === row.task_id)?.title ?? row.task_id}</span>
        {' — '}{row.created ? 'Created' : 'Existing receipt'} · {row.state}
      </li>)}</ul>
    </div>}
  </section>;
}
