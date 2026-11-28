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
    const sequence = useRef(0);
    const refresh = useCallback(async () => {
        const ticket = ++sequence.current;
        setAccess(workspaceId, null);
        setData(null);
        setError('');
        try {
            const next = await api.capabilities(workspaceId);
            if (sequence.current === ticket) {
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
    return <Context.Provider value={data}>
    {data?.mode === 'local' ? <details className="local-access-details"><summary>Local operator access</summary><div><p>Manage setup, draft work and review independently.</p><button type="button" onClick={() => { void refresh(); }}>Refresh access</button></div></details> :
            <div className={`access-status ${data?.mode === 'local' ? 'local-access-status' : ''}`} role="status">{data ? <><strong>{data.mode === 'local' ? 'Local operator' : data.role + ' access'}</strong>
      <span>{data.manage ? 'Manage setup, draft work and review independently.' : data.review ? 'Review evidence. Editing work requires an editor.' : data.edit ? 'Draft work. Approval requires an independent reviewer.' : 'Read-only. Ask an administrator if you need to contribute.'}</span>
      <button type="button" onClick={() => { void refresh(); }}>Refresh access</button></> : error ? <><span>{error}</span><button type="button" onClick={() => { void refresh(); }}>Retry access</button></> : 'Checking workspace access…'}</div>}
    {children}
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
