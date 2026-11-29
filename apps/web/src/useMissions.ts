import { useCallback, useEffect, useRef, useState } from 'react';
import { api, type Mission, type MissionPlanConfirmation } from './api';
import { ACTIVE_MISSIONS } from './missionStatus';

export function useMissions(workspaceId: string) {
  const [missions, setMissions] = useState<Mission[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const sequence = useRef(0);
  const mounted = useRef(true);
  const mutation = useRef(false);
  const polling = useRef(false);
  const paused = useRef(false);
  const [pollPaused, setPollPaused] = useState(false);

  const refresh = useCallback(async (automatic=false) => {
    if(!automatic){paused.current=false;setPollPaused(false);}
    const ticket = ++sequence.current;
    try {
      const items = await api.missions(workspaceId);
      if(mounted.current && ticket === sequence.current){
        setMissions(items);setError(null);paused.current=false;setPollPaused(false);
      }
    } catch(cause) {
      if(mounted.current && ticket === sequence.current){
        paused.current=true;setPollPaused(true);setMissions([]);
        setError(cause instanceof Error ? cause.message : 'Unable to refresh missions.');
      }
    } finally {
      if(mounted.current && ticket === sequence.current)setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    mounted.current=true;
    void refresh();
    const resumeRead=()=>{setMissions([]);setLoading(true);void refresh();};
    const expire=()=>{
      ++sequence.current;paused.current=true;setPollPaused(true);setMissions([]);setLoading(false);
      setError('Session expired. Refresh access before continuing.');
    };
    window.addEventListener('agentic_company:permissions-refresh',resumeRead);
    window.addEventListener('agentic_company:session-expired',expire);
    return()=>{
      mounted.current=false;++sequence.current;
      window.removeEventListener('agentic_company:permissions-refresh',resumeRead);
      window.removeEventListener('agentic_company:session-expired',expire);
    };
  },[refresh]);

  const hasActive=missions.some(m=>ACTIVE_MISSIONS.has(m.state));
  useEffect(()=>{
    if(!hasActive)return;
    const poll=async()=>{
      if(document.hidden||mutation.current||polling.current||paused.current)return;
      polling.current=true;
      try{await refresh(true);}finally{polling.current=false;}
    };
    const timer=window.setInterval(()=>{void poll();},15000);
    document.addEventListener('visibilitychange',poll);
    return()=>{window.clearInterval(timer);document.removeEventListener('visibilitychange',poll);};
  },[hasActive,refresh]);

  function remember(mission: Mission) {
    if (!mounted.current) return;
    ++sequence.current;
    setMissions(items => [mission, ...items.filter(item => item.id !== mission.id)]);
    setLoading(false);
  }

  async function perform(key: string, action: () => Promise<void>) {
    if (mutation.current) return;
    mutation.current = true;
    ++sequence.current;
    setBusy(key); setError(null);
    try { await action(); }
    catch (cause) { if (mounted.current) setError(cause instanceof Error ? cause.message : 'The action could not be completed.'); }
    finally {
      mutation.current = false;
      if (mounted.current) setBusy(null);
    }
  }

  async function create(objective: string): Promise<string | undefined> {
    let savedId: string | undefined;
    await perform('create', async () => {
      const saved = await api.createMission(workspaceId, objective.trim());
      savedId = saved.id;
      remember(saved);
    });
    return mounted.current ? savedId : undefined;
  }

  const requestPlan = (mission: Mission, confirmation: MissionPlanConfirmation) => perform(mission.id, async () => {
    try { remember(await api.planMission(workspaceId, mission.id, confirmation)); }
    catch (cause) { await refresh(); throw cause; }
  });
  const approve = (mission: Mission, expectedProjectId?: string) => perform(mission.id, async () => {
    if (!mission.plan_sha256 || (mission.assistant_repair && !expectedProjectId)) {
      await refresh();
      throw new Error('Review the current plan before approval.');
    }
    try { await api.approveMission(workspaceId, mission.id, mission.plan_sha256, expectedProjectId); }
    catch (cause) { await refresh(); throw cause; }
    await refresh();
  });
  return { missions, loading, busy, error, pollPaused, refresh, remember, create, requestPlan, approve };
}
export type MissionStore = ReturnType<typeof useMissions>;
