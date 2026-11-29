import { useCallback, useEffect, useRef, useState } from 'react';
import { api, type MissionTask, type OrgAgent, type OrgCollaboration } from './api';

export function useMissionTasks(workspaceId: string, missionId: string) {
  const [tasks, setTasks] = useState<MissionTask[]>([]);
  const [agents, setAgents] = useState<OrgAgent[]>([]);
  const [collabs, setCollabs] = useState<OrgCollaboration[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sequence = useRef(0);
  const mounted = useRef(true);
  const mutation = useRef(false);
  const polling = useRef(false);
  const refresh = useCallback(async (showLoading = true) => {
    const ticket = ++sequence.current;
    if (showLoading) setLoading(true);
    try {
      const [nextTasks, nextAgents, nextCollabs] = await Promise.all([
        api.missionTasks(workspaceId, missionId), api.orgAgents(workspaceId), api.orgCollaborations(workspaceId),
      ]);
      if (mounted.current && ticket === sequence.current) {
        setTasks(nextTasks); setAgents(nextAgents); setCollabs(nextCollabs); setError(null);
      }
    } catch (cause) {
      if (mounted.current && ticket === sequence.current) {setTasks([]);setAgents([]);setCollabs([]);setError(cause instanceof Error ? cause.message : 'Could not load Tasks.');}
    } finally { if (mounted.current && ticket === sequence.current) setLoading(false); }
  }, [workspaceId, missionId]);
  useEffect(() => {
    mounted.current = true;
    void refresh();
    const resumeRead = () => { void refresh(); };
    window.addEventListener('agentic_company:permissions-refresh', resumeRead);
    return () => { mounted.current = false; ++sequence.current; window.removeEventListener('agentic_company:permissions-refresh', resumeRead); };
  }, [refresh]);
  const hasActive = tasks.some(task => task.state === 'active');
  useEffect(() => {
    if (!hasActive) return;
    const poll = async () => {
      if (document.hidden || mutation.current || polling.current) return;
      polling.current = true;
      try { await refresh(false); } finally { polling.current = false; }
    };
    const timer = window.setInterval(() => { void poll(); }, 3500);
    document.addEventListener('visibilitychange', poll);
    return () => { window.clearInterval(timer); document.removeEventListener('visibilitychange', poll); };
  }, [hasActive, refresh]);
  async function act(action: () => Promise<unknown>) {
    if (mutation.current) return;
    mutation.current = true; ++sequence.current; setBusy(true); setError(null);
    try { await action(); if (mounted.current) await refresh(); }
    catch (cause) { if (mounted.current) {await refresh();setError(cause instanceof Error ? cause.message : 'Task action failed. Refresh before retrying.');} }
    finally { mutation.current = false; if (mounted.current) setBusy(false); }
  }
  return { tasks, agents, collabs, loading, busy, error, setError, refresh, act };
}
