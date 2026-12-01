import {useCallback, useEffect, useState} from 'react';
import {api, type ActionReadinessAction, type ActionReadinessScope, type ActionReadinessView} from './api';
import {useAccess} from './Access';
import {readContextVersion} from './pendingReads';

type Snapshot = {key: string; data: ActionReadinessView | null; error: string; loading: boolean};

export function useActionReadiness(workspaceId: string, action: ActionReadinessAction, scope: ActionReadinessScope = {}) {
  const access = useAccess();
  const context = readContextVersion();
  const scopeKey = JSON.stringify(scope);
  const accessKey = JSON.stringify(access);
  const [revision, setRevision] = useState(0);
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const key = JSON.stringify([workspaceId, action, scopeKey, context, accessKey, revision]);
  const refresh = useCallback(() => setRevision(value => value + 1), []);

  useEffect(() => {
    let active = true;
    if (!access) {
      setSnapshot(null);
      return () => { active = false; };
    }
    const requestKey = key;
    setSnapshot({key: requestKey, data: null, error: '', loading: true});
    void api.actionReadiness(workspaceId, action, JSON.parse(scopeKey) as ActionReadinessScope).then(data => {
      if (active && requestKey === JSON.stringify([workspaceId, action, scopeKey, readContextVersion(), JSON.stringify(access), revision])) {
        setSnapshot({key: requestKey, data, error: '', loading: false});
      }
    }).catch(cause => {
      if (active && requestKey === JSON.stringify([workspaceId, action, scopeKey, readContextVersion(), JSON.stringify(access), revision])) {
        setSnapshot({key: requestKey, data: null, error: cause instanceof Error ? cause.message : 'Readiness could not be checked.', loading: false});
      }
    });
    return () => { active = false; };
  }, [workspaceId, action, scopeKey, accessKey, context, revision, key]);

  useEffect(() => {
    const invalidate = () => { setSnapshot(null); setRevision(value => value + 1); };
    window.addEventListener('agentic_company:permissions-refresh', invalidate);
    window.addEventListener('agentic_company:session-expired', invalidate);
    window.addEventListener('agentic_company:action-readiness-invalidated', invalidate);
    return () => {
      window.removeEventListener('agentic_company:permissions-refresh', invalidate);
      window.removeEventListener('agentic_company:session-expired', invalidate);
      window.removeEventListener('agentic_company:action-readiness-invalidated', invalidate);
    };
  }, []);

  useEffect(() => {
    const expiresAt = snapshot?.data?.stale_after;
    if (!expiresAt || snapshot?.key !== key) return;
    const delay = Date.parse(expiresAt) - Date.now();
    if (delay <= 0) {
      setSnapshot(null);
      setRevision(value => value + 1);
      return;
    }
    const timer = window.setTimeout(() => {
      setSnapshot(null);
      setRevision(value => value + 1);
    }, delay);
    return () => window.clearTimeout(timer);
  }, [snapshot?.data?.stale_after, snapshot?.key, key]);

  const current = snapshot?.key === key ? snapshot : null;
  const expired = !!current?.data && Date.parse(current.data.stale_after) <= Date.now();
  return {
    data: expired ? null : current?.data ?? null,
    error: current?.error ?? '',
    loading: !access || !current || current.loading,
    stale: expired,
    refresh,
  };
}
