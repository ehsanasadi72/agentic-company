import { ActionButton, ActionForm } from './Access';
import { useState, type FormEvent } from 'react';
import type { OperatingModel } from './api';
import './DirectorPanel.css';

type Perspective = OperatingModel | 'research';
const VIEWS: { id: Perspective; title: string; guidance: string }[] = [
  { id: 'company', title: 'Company', guidance: 'Describe the company outcome or operational objective.' },
  { id: 'team', title: 'Team', guidance: 'Describe what the team needs to achieve.' },
  { id: 'project', title: 'Project', guidance: 'Describe a project outcome or change request.' },
  { id: 'mission', title: 'Mission', guidance: 'Describe one bounded mission and its acceptance criteria.' },
  { id: 'research', title: 'Research', guidance: 'Describe a question or experiment to investigate.' },
  { id: 'custom', title: 'Custom', guidance: 'Describe your goal in your own words.' },
];
function readView(workspaceId: string, fallback: OperatingModel): Perspective {
  try {
    const value = localStorage.getItem('agentic_company.view.' + workspaceId);
    if (VIEWS.some(v => v.id === value)) return value as Perspective;
  } catch { /* The view remains usable without browser storage. */ }
  return fallback;
}
export default function DirectorPanel({ workspaceId, defaultPerspective, objective, onObjectiveChange, busy, onSubmit }: {
  workspaceId: string; defaultPerspective: OperatingModel; objective: string;
  onObjectiveChange: (value: string) => void; busy: boolean; onSubmit: () => Promise<void>;
}) {
  const [view, setView] = useState<Perspective>(() => readView(workspaceId, defaultPerspective));
  const choice = VIEWS.find(v => v.id === view)!;
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (objective.trim().length >= 10 && !busy) await onSubmit();
  }
  return <section className="director-panel" aria-label="New mission">
    <div className="director-header"><div><p className="eyebrow">START WITH AN OUTCOME</p>
      <h2>What would you like to accomplish?</h2></div></div>
    <ActionForm permission="edit" className="director-composer" onSubmit={event => { void submit(event); }}>
      <label htmlFor="director-goal">Mission objective</label>
      <textarea id="director-goal" autoFocus required minLength={10} maxLength={5000} rows={4}
        value={objective} onChange={event => onObjectiveChange(event.target.value)} placeholder={choice.guidance}/>
      <div className="director-actions"><small>After saving, choose an Agent and review its model estimate.</small>
        <ActionButton permission="edit" type="submit" disabled={busy || objective.trim().length < 10}>{busy ? 'Saving mission…' : 'Save mission'}</ActionButton></div>
    </ActionForm>
    <details className="goal-context"><summary>Goal context · {choice.title}</summary>
      <div className="perspective-choices" aria-label="Workspace view perspective">{VIEWS.map(item =>
        <button key={item.id} type="button" aria-pressed={view === item.id} onClick={() => {
          setView(item.id);
          try { localStorage.setItem('agentic_company.view.' + workspaceId, item.id); } catch { /* Optional preference only. */ }
        }}>{item.title}</button>)}</div>
      <p className="director-hint">Changes the writing prompt only. Workspace permissions, repositories and operating model stay the same.</p>
    </details>
  </section>;
}
