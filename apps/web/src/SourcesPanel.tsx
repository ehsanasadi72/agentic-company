import { ActionButton, ActionForm } from './Access';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { api, type Checkout, type GitWorktree, type RepositorySource } from './api';
import './SourcesPanel.css';

type Props = { workspaceId: string };
type WorktreesByCheckout = Record<string, GitWorktree[]>;

const stateLabel: Record<string, string> = {
  unverified: 'Unverified', reachable: 'Public read confirmed', auth_required: 'Credentials needed',
  unreachable: 'Not reachable', queued: 'Queued', running: 'Preparing…', ready: 'Ready', failed: 'Action needed',
};

export default function SourcesPanel({ workspaceId }: Props) {
  const [sources, setSources] = useState<RepositorySource[]>([]);
  const [checkouts, setCheckouts] = useState<Checkout[]>([]);
  const [trees, setTrees] = useState<WorktreesByCheckout>({});
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState(false);
  const [url, setUrl] = useState('');
  const [profile, setProfile] = useState('');
  const [taskLabels, setTaskLabels] = useState<Record<string, string>>({});
  const [taskForms, setTaskForms] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    const [allSources, allCheckouts] = await Promise.all([api.sources(workspaceId), api.checkouts(workspaceId)]);
    const result = await Promise.all(allCheckouts.map(async checkout => (
      [checkout.id, await api.worktrees(workspaceId, checkout.id)] as const
    )));
    setError(null);
    setSources(allSources);
    setCheckouts(allCheckouts);
    setTrees(Object.fromEntries(result));
  }, [workspaceId]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    void refresh().catch(err => { if (active) setError(err instanceof Error ? err.message : 'Unable to load repositories'); })
      .finally(() => { if (active) setLoading(false); });
    const timer = window.setInterval(() => {
      if (!active) return;
      void refresh().catch(() => { /* Keep last known state; next poll may recover. */ });
    }, 3000);
    return () => { active = false; window.clearInterval(timer); };
  }, [refresh]);

  async function action(key: string, fn: () => Promise<unknown>) {
    if (busy) return;
    setBusy(key);
    setError(null);
    try { await fn(); await refresh(); }
    catch (err) { setError(err instanceof Error ? err.message : 'Operation failed'); }
    finally { setBusy(null); }
  }

  async function addSource(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!url.trim()) return;
    await action('link', async () => {
      await api.linkSource(workspaceId, url.trim());
      setUrl('');
      setExpanded(false);
    });
  }

  const bySource = Object.fromEntries(checkouts.map(checkout => [checkout.source_id, checkout]));

  return (
    <section className="sources-panel" aria-label="Workspace repositories">
      <div className="sources-heading">
        <div>
          <p className="eyebrow">OPTIONAL CODE SOURCES</p>
          <h2>Repositories <span className="sources-count">{sources.length}</span></h2>
          <p>Link code only when needed. A company, team or mission can start without repositories.</p>
        </div>
        <ActionButton permission="edit" className="sources-add" aria-expanded={expanded} onClick={() => { setExpanded(!expanded); setError(null); }}>
          {expanded ? 'Cancel' : '+ Link repository'}
        </ActionButton>
      </div>
      {error && <p className="sources-error" role="alert">{error}</p>}
      {expanded && (
        <ActionForm permission="edit" onSubmit={event => { void addSource(event); }} className="sources-form">
          <label htmlFor="source-url">Git repository URL</label>
          <div className="sources-form-row">
            <input id="source-url" autoFocus required maxLength={500} value={url}
              onChange={event => setUrl(event.target.value)}
              placeholder="https://github.com/team/repository.git" />
            <ActionButton permission="edit" type="submit" disabled={busy !== null || !url.trim()}>Save link</ActionButton>
          </div>
          <small>HTTPS or Git SSH. Never paste passwords, access tokens or credentials into the URL.</small>
        </ActionForm>
      )}
      {loading ? <p className="sources-empty">Loading repositories…</p> : sources.length === 0 ? (
        <p className="sources-empty">No code linked yet. Your workspace is still ready to use.</p>
      ) : (
        <div className="sources-list">
          {sources.map(source => {
            const checkout = bySource[source.id];
            const worktrees = checkout ? (trees[checkout.id] ?? []) : [];
            const active = !!checkout && ['queued', 'running'].includes(checkout.state);
            return (
              <div key={source.id} className="repository-card">
                <div className="source-item">
                  <span className="source-symbol" aria-hidden="true">⌁</span>
                  <div className="source-details"><strong>{source.name}</strong><small title={source.url}>{source.url}</small></div>
                  <span className="source-state">{stateLabel[source.connection_state] ?? source.connection_state}</span>
                  <ActionButton permission="edit" className="source-verify" disabled={busy !== null || !source.url.startsWith('https://')}
                    title={source.url.startsWith('https://') ? 'Check public Git read access without credentials' : 'Public access check is HTTPS-only'}
                    onClick={() => { void action('verify:' + source.id, () => api.verifySource(workspaceId, source.id)); }}>
                    {busy === 'verify:' + source.id ? 'Checking…' : 'Check public access'}
                  </ActionButton>
                </div>
                <div className="checkout-actions">
                  {!checkout || checkout.state === 'failed' ? (
                    <>
                      <label className="small-field">
                        Credential profile <span>(optional, admin-configured)</span>
                        <input aria-label={'Credential profile for ' + source.name} value={profile}
                          placeholder="public / profile ID" maxLength={64}
                          onChange={e => setProfile(e.target.value)} />
                      </label>
                      <ActionButton permission="edit" className="source-verify" disabled={busy !== null}
                        onClick={() => { void action('prepare:' + source.id, async () => {
                          if (checkout?.state === 'failed') await api.retryCheckout(workspaceId, checkout.id, profile.trim() || null);
                          else await api.checkout(workspaceId, source.id, profile.trim() || null);
                        }); }}>
                        {checkout?.state === 'failed' ? 'Retry checkout' : 'Prepare workspace'}
                      </ActionButton>
                    </>
                  ) : (
                    <div className="checkout-summary" aria-live="polite">
                      <span className="source-state">{stateLabel[checkout.state] ?? checkout.state}</span>
                      {active && <small>Managed worker is preparing this repository. Status updates automatically.</small>}
                      {checkout.state === 'ready' && <small>Checked out at {checkout.revision_sha?.slice(0, 10)} · no code executed</small>}
                    </div>
                  )}
                </div>
                {checkout?.state === 'failed' && <p className="sources-error" role="alert">Checkout stopped: {checkout.error_code}. Check Git access/profile settings; no automatic retry.</p>}
                {checkout?.state === 'ready' && (
                  <div className="checkout-ready">
                    <p><strong>Detected stack</strong> <span className="stack-tags">
                      {(checkout.stack?.technologies.length ? checkout.stack.technologies : ['Unknown']).map(value => <em key={value}>{value}</em>)}
                    </span></p>
                    <small>Static file inspection only{checkout.stack?.monorepo_hint ? ' · monorepo detected' : ''}
                      {checkout.stack?.truncated ? ' · scan limit reached' : ''}. No dependencies installed or tests executed.</small>
                    <div className="worktrees-header"><strong>Task worktrees</strong>
                      <ActionButton permission="edit" className="source-verify" onClick={() => setTaskForms(old => ({ ...old, [checkout.id]: !old[checkout.id] }))}>+ New isolated worktree</ActionButton>
                    </div>
                    {taskForms[checkout.id] && (
                      <ActionForm permission="edit" className="sources-form" onSubmit={event => {
                        event.preventDefault();
                        const label = (taskLabels[checkout.id] ?? '').trim();
                        if (!label) return;
                        void action('worktree:' + checkout.id, async () => {
                          await api.addWorktree(workspaceId, checkout.id, label);
                          setTaskForms(old => ({ ...old, [checkout.id]: false }));
                        });
                      }}>
                        <label htmlFor={'task-' + checkout.id}>Task identifier (letters/digits/dash/underscore)</label>
                        <div className="sources-form-row">
                          <input id={'task-' + checkout.id} maxLength={64} placeholder="e.g. fix-checkout" required
                            value={taskLabels[checkout.id] ?? ''}
                            onChange={e => setTaskLabels(old => ({ ...old, [checkout.id]: e.target.value }))} />
                          <ActionButton permission="edit" type="submit" disabled={busy !== null}>Create worktree</ActionButton>
                        </div>
                      </ActionForm>
                    )}
                    {worktrees.length === 0 ? <p className="sources-empty">No task worktrees yet.</p> : (
                      <div className="worktree-list">{worktrees.map(tree => (
                        <div className="worktree-item" key={tree.id}>
                          <div><strong>{tree.task_label}</strong><small>{tree.branch}</small></div>
                          <span className="source-state">{stateLabel[tree.state] ?? tree.state}</span>
                          {tree.state === 'failed' && <ActionButton permission="edit" className="source-verify" disabled={busy !== null}
                            onClick={() => { void action('tree:' + tree.id, () => api.retryWorktree(workspaceId, tree.id)); }}>Retry</ActionButton>}
                          {tree.error_code && <small>{tree.error_code}</small>}
                        </div>
                      ))}</div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
      <p className="sources-disclaimer">Clone and worktree operations run in an isolated Git worker. Private credentials stay in worker-mounted files, never in the browser or database. Local development only.</p>
    </section>
  );
}
