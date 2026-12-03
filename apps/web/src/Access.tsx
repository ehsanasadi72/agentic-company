import { createContext, useCallback, useContext, useEffect, useRef, useState, type ButtonHTMLAttributes, type FormHTMLAttributes, type ReactNode } from 'react';
import { api } from './api';
import { setAccess, type Capabilities } from './accessState';
const Context = createContext<Capabilities | null>(null);
export function useAccess() { return useContext(Context); }
export function ActionButton({ permission = 'edit', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & {
    permission?: 'edit' | 'review' | 'manage';
}) {
    const access = useAccess();
    return access?.[permission] ? <button {...props}/> : null;
}
export function AccessProvider({ workspaceId, children }: {
    workspaceId: string;
    children: ReactNode;
}) {
    const [data, setData] = useState<Capabilities | null>(null);
    const [error, setError] = useState('');
    const [managedGuard, setManagedGuard] = useState(false);
    const sequence = useRef(0);
    const refresh = useCallback(async () => {
        const ticket = ++sequence.current;
        setAccess(workspaceId, null);
        setData(null);
        setError('');
        try {
            const next = await api.capabilities(workspaceId);
            if (sequence.current === ticket) {
                setManagedGuard(next.role_source === "managed");
                setAccess(workspaceId, next);
                setData(next);
            }
        }
        catch (cause) {
            if (sequence.current === ticket)
                setError(cause instanceof Error ? cause.message : 'Access unavailable');
        }
    }, [workspaceId]);
    useEffect(() => {
        void refresh();
        const expire = () => { ++sequence.current; setAccess(workspaceId, null); setData(null); setError('Session expired. Sign in again to continue.'); };
        const update = () => { void refresh(); };
        window.addEventListener('agentic_company:session-expired', expire);
        window.addEventListener('agentic_company:permissions-refresh', update);
        return () => { ++sequence.current; setAccess(workspaceId, null); window.removeEventListener('agentic_company:session-expired', expire); window.removeEventListener('agentic_company:permissions-refresh', update); };
    }, [refresh, workspaceId]);
    useEffect(() => {
        if (data?.role_source !== "managed") return;
        let cancelled = false;
        let checking = false;
        const ticket = sequence.current;
        const invalidate = () => {
            if (cancelled || sequence.current !== ticket) return;
            ++sequence.current; setAccess(workspaceId, null); setData(null);
            setError("Managed access must be revalidated. Sign in again if access has expired.");
            window.dispatchEvent(new Event("agentic_company:permissions-refresh"));
        };
        const check = async () => {
            if (checking || cancelled || sequence.current !== ticket) return;
            checking = true;
            try {
                const next = await api.capabilities(workspaceId);
                if (cancelled || sequence.current !== ticket) return;
                if (next.role_source !== "managed" || !next.managed_fresh_for || next.managed_fresh_for <= 0) {
                    invalidate(); return;
                }
                setAccess(workspaceId, next); setData(next);
            } catch { invalidate(); }
            finally { checking = false; }
        };
        const interval = window.setInterval(() => { void check(); }, 15000);
        const expiry = window.setTimeout(invalidate, Math.max(0, Math.min(180, data.managed_fresh_for ?? 0) * 1000));
        const focus = () => { void check(); };
        window.addEventListener("focus", focus);
        return () => { cancelled = true; window.clearInterval(interval); window.clearTimeout(expiry); window.removeEventListener("focus", focus); };
    }, [data, workspaceId]);
    return <Context.Provider value={data}>
    {data?.mode !== 'local' && <div className="access-status" role="status">{data ? <><strong>{data.role + ' access'}{data.role_source === 'managed' ? ' · Directory-managed' : ''}</strong>
      <span>{data.manage ? 'Manage setup, draft work and review independently.' : data.review ? 'Review evidence. Editing work requires an editor.' : data.edit ? 'Draft work. Approval requires an independent reviewer.' : data.role_source === 'managed' ? 'Read-only directory lease. Sign in again when it expires.' : 'Read-only. Ask an administrator if you need to contribute.'}</span>
      <button type="button" onClick={() => { void refresh(); }}>Refresh access</button></> : error ? <><span>{error}</span><button type="button" onClick={() => { void refresh(); }}>Retry access</button></> : 'Checking workspace access…'}</div>}
    {managedGuard && !data ? <p role="status">Workspace content hidden until access is confirmed. <a href="/api/auth/login">Sign in again</a></p> : children}
    {data?.mode === 'local' && <details className="local-access-details"><summary>Local operator access</summary>
      <div><p>Manage setup, draft work and review independently.</p><button type="button" onClick={() => { void refresh(); }}>Refresh access</button></div>
    </details>}
  </Context.Provider>;
}
export function ActionForm({ permission = 'edit', children, onSubmit, ...props }: FormHTMLAttributes<HTMLFormElement> & {
    permission?: 'edit' | 'review' | 'manage';
}) {
    const access = useAccess();
    return <form {...props} onSubmit={event => { if (!access?.[permission]) {
        event.preventDefault();
        return;
    } onSubmit?.(event); }}><fieldset className="permission-fields" disabled={!access?.[permission]}>{children}</fieldset></form>;
}
