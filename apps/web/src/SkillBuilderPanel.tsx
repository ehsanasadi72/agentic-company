import { ActionButton, ActionForm } from './Access';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { api, type SkillManifest, type SkillRevision, type SkillSummary } from './api';
import './SkillBuilderPanel.css';
import ResourceHistory from './ResourceHistory';

export default function SkillBuilderPanel({ workspaceId, onSkillsChange }: {
  workspaceId: string;
  onSkillsChange?: () => void;
}) {
  const [skills, setSkills] = useState<SkillSummary[]>([]);
  const [revisions, setRevisions] = useState<SkillRevision[]>([]);
  const [history, setHistory] = useState<Awaited<ReturnType<typeof api.skillHistory>>>([]);
  const [slug, setSlug] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [instructions, setInstructions] = useState('');
  const [scope, setScope] = useState<SkillManifest['scope']>('consultation');
  const [selectedSlug, setSelectedSlug] = useState('');
  const [selectedRev, setSelectedRev] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const loadSequence = useRef(0);

  async function reload(target = selectedSlug, { keepRevision = true } = {}) {
    const ticket = ++loadSequence.current;
    const detail = target
      ? Promise.all([
        api.skillRevisions(workspaceId, target), api.skillHistory(workspaceId, target),
      ])
      : Promise.resolve([[], []] as const);
    const [list, [rows, events]] = await Promise.all([api.skills(workspaceId), detail]);
    if (ticket !== loadSequence.current) return;
    const scoped = rows.filter(row => row.workspace_id === workspaceId && row.slug === target);
    setSkills(list);
    setRevisions(scoped);
    setHistory([...events]);
    setSelectedRev(previous => keepRevision && scoped.some(r => r.id === previous)
      ? previous : scoped[0]?.id ?? '');
    onSkillsChange?.();
  }

  useEffect(() => {
    const ticket = ++loadSequence.current;
    setSkills([]);
    setRevisions([]);
    setHistory([]);
    setSelectedSlug('');
    setSelectedRev('');
    setError(null);
    void api.skills(workspaceId).then(rows => { if (ticket === loadSequence.current) setSkills(rows); })
      .catch(() => { if (ticket === loadSequence.current) setError('Could not load skills'); });
    return () => { loadSequence.current += 1; };
  }, [workspaceId]);

  async function select(slugValue: string) {
    setSelectedSlug(slugValue);
    setError(null);
    setRevisions([]);
    setHistory([]);
    setSelectedRev('');
    const ticket = loadSequence.current + 1;
    try {
      await reload(slugValue, { keepRevision: false });
    } catch (cause) {
      if (ticket === loadSequence.current)
        setError(cause instanceof Error ? cause.message : 'Cannot load skill revisions');
    }
  }

  async function execute(action?: () => Promise<unknown>, target = selectedSlug) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try { if (action) await action(); await reload(target); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Skill action failed'); }
    finally { setBusy(false); }
  }

  async function propose(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = slug.trim();
    const prior = skills.find(x => x.slug === normalized);
    await execute(async () => {
      const created = await api.proposeSkill(workspaceId, {
        slug: normalized, title: title.trim(), description: description.trim(),
        instructions: instructions.trim(),
        mode: 'advisory_prompt', scope,
      }, prior?.latest_version ?? 0);
      setSelectedSlug(normalized);
      setSelectedRev(created.id);
      setRevisions([created]);
      setTitle('');
      setDescription('');
      setInstructions('');
    }, normalized);
  }

  const selected = skills.find(x => x.slug === selectedSlug);
  const revision = revisions.find(r => r.id === selectedRev && r.slug === selectedSlug && r.workspace_id === workspaceId);
  const active = revisions.find(r => r.id === selected?.revision_id);
  const restoring = active && revision && revision.version < active.version;
  const diff = revision && active && revision.id !== active.id
    ? (['scope', 'title', 'description', 'instructions'] as const)
        .filter(field => revision.manifest[field] !== active.manifest[field])
        .map(field => ({field, before: active.manifest[field], after: revision.manifest[field]}))
    : [];
  return <section className="skill-builder" aria-label="Versioned advisory skills">
    <h3>Skill Builder</h3>
    <p>Agents use activated guidance in the selected execution scope.</p>
    {error && <p role="alert" className="skill-builder-error">{error}</p>}
    <ActionForm permission="edit" className="skill-builder-form" onSubmit={e => { void propose(e); }}>
      <label>Skill ID <input value={slug} pattern="[a-z][a-z0-9-]{2,63}" required
        maxLength={64} placeholder="incident-diagnosis" onChange={e => setSlug(e.target.value)} /></label>
      <label>Title <input value={title} required minLength={3} maxLength={100}
        placeholder="Incident Diagnosis" onChange={e => setTitle(e.target.value)} /></label>
      <label>Description <textarea value={description} required minLength={10} maxLength={600}
        rows={2} onChange={e => setDescription(e.target.value)} /></label>
      <label>Execution scope <select value={scope} onChange={event=>setScope(event.currentTarget.value as SkillManifest['scope'])}>
        <option value="consultation">Specialist consultation</option>
        <option value="conversation">Assistant and Agent Chat</option>
        <option value="planning">Mission planning</option>
      </select></label>
      <label>Guidance <textarea value={instructions} required
        minLength={20} maxLength={4000} rows={4}
        placeholder="Identify uncertainty and propose a safe next diagnostic."
        onChange={e => setInstructions(e.target.value)} /></label>
      <ActionButton permission="edit" disabled={busy || slug.trim().length < 3 || instructions.trim().length < 20 ||
        title.trim().length < 3 || description.trim().length < 10}>Propose immutable revision</ActionButton>
    </ActionForm>
    {skills.length > 0 && <div className="skill-builder-actions">
      <label>Review skill
        <select value={selectedSlug} disabled={busy} onChange={e => { void select(e.target.value); }}>
          <option value="">Choose a Skill</option>
          {skills.map(s => <option key={s.slug} value={s.slug}>
            {s.slug} · latest v{s.latest_version} {s.active ? ' · active v'+(s.active_version??'?') : ' · inactive'}
          </option>)}
        </select>
      </label>
      {selected && <>
        <p>Latest revision v{selected.latest_version}. {selected.active ? "Active revision v"+(selected.active_version??"unknown")+" is the current guidance." : "No active guidance."} Reviewing a revision does not activate it or certify native behavior.</p>
        <label>Revision
          <select aria-label="Skill revision" value={selectedRev} disabled={busy}
            onChange={e => setSelectedRev(e.target.value)}>
            {revisions.map(r => <option value={r.id} key={r.id}>
              v{r.version} · {r.evaluation_state.replaceAll('_', ' ')}{r.id === selected.revision_id ? ' · active' : ''}
            </option>)}
          </select>
        </label>
        {revision && <div className="skill-builder-review">
          <strong>{revision.manifest.title}</strong>
          <small>Execution scope: {revision.manifest.scope}</small>
          <small>SHA-256: {revision.content_sha256.slice(0, 20)}…</small>
          <p>{revision.manifest.description}</p>
          <p>{revision.manifest.instructions}</p>
          <p>Schema and hash: {revision.evaluation_state === 'pending' ? 'not checked' :
              revision.evaluation_state === 'schema_valid' ? 'passed' : 'failed'}. Behavior evaluation: not run.</p>
          {active && revision.id !== active.id && <section className="template-file-review" aria-label="Active and selected revision comparison">
            <h4>Compare active v{active.version} with selected v{revision.version}</h4>
            {diff.length > 0 ? <dl>{diff.map(change => <div key={change.field}>
              <dt>{change.field}</dt>
              <dd><span>Active</span><pre>{change.before}</pre></dd>
              <dd><span>Selected</span><pre>{change.after}</pre></dd>
            </div>)}</dl> : <p>The selected guidance matches the active revision.</p>}
          </section>}
          {revision.id === selected.revision_id && <p>This revision is active.</p>}
          {selected.active && !active && <p role="status">Refresh to load the active revision before replacing it.</p>}
          <div className="skill-builder-buttons">
            {revision.evaluation_state === 'pending' &&
              <ActionButton permission="edit" disabled={busy} onClick={() => void execute(() =>
                api.evaluateSkill(workspaceId, revision))}>Check schema and hash</ActionButton>}
            {revision.evaluation_state === 'schema_valid' && revision.id !== selected.revision_id &&
              <ActionButton permission="manage" disabled={busy || (selected.active && !active)} onClick={() => void execute(() =>
                api.activateSkill(workspaceId, revision, selected.generation))}>
                {restoring ? `Restore reviewed revision v${revision.version}` : 'Activate reviewed revision'}
              </ActionButton>}
            {selected.active && <ActionButton permission="manage" disabled={busy} onClick={() => void execute(() =>
              api.deactivateSkill(workspaceId, selected.slug, selected.generation))}>
              Deactivate
            </ActionButton>}
          </div>
          <small>Every activation changes a versioned pointer and leaves an audit event. Protected changes still require separate approval.</small>
        </div>}
        <div><button type="button" disabled={busy} onClick={() => void execute()}>Refresh skill revisions</button></div>
        <details><summary>Exact revision history and comparison</summary>
          <ResourceHistory key={workspaceId+':'+selected.slug} workspaceId={workspaceId} resourceId={selected.slug} kind="skill" refreshVersion={selected.latest_version}/>
        </details>
      </>}
      {history.length > 0 && <div className="skill-builder-history">
        <strong>Activation history</strong>
        <ul>{[...history].reverse().map((event, index) => <li key={`${event.to_generation}-${index}`}>
          <span>Generation {event.from_generation} → {event.to_generation}: {event.kind}</span>
          <small>{event.to_revision_id ? `Revision ${event.to_revision_id.slice(0, 8)}` : 'No active revision'} · {new Date(event.timestamp).toLocaleString()}</small>
        </li>)}</ul>
        <small>This records local-owner actions; it does not identify an authenticated user.</small>
      </div>}
    </div>}
  </section>;
}
