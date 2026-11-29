import { useEffect, useId, useRef, useState } from 'react';
import { api, type BrowserSession, type BrowserSessionPage } from '../api';
import { UiButton, UiDialog } from '../ui/Primitives';
import './AccountMenu.css';

const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'medium' });

function SessionTimes({ session }: { session: BrowserSession }) {
  return <div className="account-session-times">
    <span>{session.created_at === null ? 'Start time unavailable' : `Started ${timeFormat.format(session.created_at * 1000)}`}</span>
    <span>Expires {timeFormat.format(session.expires_at * 1000)}</span>
  </div>;
}

export default function AccountMenu({ displayName, onSignOut }: { displayName?: string; onSignOut: () => void }) {
  const menu = useRef<HTMLDetailsElement>(null);
  const trigger = useRef<HTMLElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const cancelButton = useRef<HTMLButtonElement>(null);
  const heading = useId();
  const openVersion = useRef(0);
  const [page, setPage] = useState<BrowserSessionPage | null>(null);
  const [selected, setSelected] = useState<BrowserSession | null>(null);
  const [busy, setBusy] = useState<'loading' | 'revoking' | null>(null);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  const [refreshRequired, setRefreshRequired] = useState(false);

  useEffect(() => {
    if (selected) cancelButton.current?.focus();
    else if (dialog.current?.open) closeButton.current?.focus();
  }, [selected]);

  async function load(after: string | null = null) {
    const version = openVersion.current;
    setBusy('loading');
    setError('');
    setStatus('');
    try {
      const result = await api.browserSessions(after);
      if (version !== openVersion.current) return;
      setPage(previous => after && previous
        ? { ...result, other_sessions: [...previous.other_sessions, ...result.other_sessions] }
        : result);
      setRefreshRequired(false);
    } catch (cause) {
      if (version === openVersion.current) setError((cause as Error).message);
    } finally {
      if (version === openVersion.current) setBusy(null);
    }
  }

  function open() {
    if (menu.current) menu.current.open = false;
    setPage(null);
    setSelected(null);
    setRefreshRequired(false);
    dialog.current?.showModal();
    closeButton.current?.focus();
    void load();
  }

  async function revoke(target: BrowserSession) {
    setBusy('revoking');
    setError('');
    setStatus('');
    try {
      await api.revokeBrowserSession(target.id);
      setPage(previous => previous && {
        ...previous, other_sessions: previous.other_sessions.filter(session => session.id !== target.id),
      });
      setStatus('This session has been signed out.');
    } catch (cause) {
      setError((cause as Error).message);
      setRefreshRequired(true);
    } finally {
      setSelected(null);
      setBusy(null);
    }
  }

  return <>
    <details ref={menu} className="account-menu">
      <summary ref={trigger} title={displayName}>Account</summary>
      <div className="account-menu-actions">
        <button type="button" onClick={open} aria-haspopup="dialog">Manage sessions</button>
        <button type="button" onClick={onSignOut}>Sign out{displayName ? ' · ' + displayName : ''}</button>
      </div>
    </details>
    <UiDialog ref={dialog} returnFocusRef={trigger} aria-labelledby={heading} className="account-sessions-dialog"
      onClose={() => { openVersion.current++; }}
      onCancel={event => { if (busy === 'revoking') event.preventDefault(); }}>
      <header>
        <h2 id={heading}>Browser sessions</h2>
        <button ref={closeButton} type="button" disabled={busy === 'revoking'} onClick={() => dialog.current?.close()}>Close</button>
      </header>
      {error && <p role="alert">{error}</p>}
      {status && <p role="status">{status}</p>}
      {busy === 'loading' && <p role="status">Loading sessions…</p>}
      {page && <>
        <div className="account-session-row">
          <div><strong>This browser</strong><SessionTimes session={page.current}/></div>
        </div>
        <h3>Other browsers</h3>
        {page.other_sessions.length > 0 && <ul className="account-session-list">
          {page.other_sessions.map(session => <li key={session.id} className="account-session-row">
            <SessionTimes session={session}/>
            {selected?.id === session.id
              ? <div className="account-session-confirm" role="group" aria-label="Confirm session revocation">
                  <span>Sign out this browser?</span>
                  <button ref={cancelButton} type="button" disabled={!!busy} onClick={() => setSelected(null)}>Cancel</button>
                  <UiButton disabled={!!busy} onClick={() => void revoke(session)}>
                    {busy === 'revoking' ? 'Revoking…' : 'Confirm revoke'}
                  </UiButton>
                </div>
              : <UiButton disabled={!!busy || !!selected || refreshRequired}
                  onClick={() => { setStatus(''); setSelected(session); }}>Revoke session</UiButton>}
          </li>)}
        </ul>}
        {page.other_sessions.length === 0 && !page.next_cursor && <p>No other active browser sessions.</p>}
      </>}
      <footer>
        <UiButton disabled={!!busy || !!selected} onClick={() => void load()}>Refresh</UiButton>
        {page?.next_cursor && <UiButton disabled={!!busy || !!selected || refreshRequired}
          onClick={() => void load(page.next_cursor)}>Load more</UiButton>}
      </footer>
    </UiDialog>
  </>;
}
