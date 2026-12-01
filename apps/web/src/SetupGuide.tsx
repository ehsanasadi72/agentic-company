import { useEffect, useState } from 'react';
import { api, type SetupStatus } from './api';
import {useAccess} from './Access';
import { workspacePath } from './routes';
import ActionReadiness from './ui/ActionReadiness';
export default function SetupGuide({workspaceId}: {workspaceId:string}) {
  const canManage = useAccess()?.manage === true;
  const [data,setData]=useState<SetupStatus|null>(null),[error,setError]=useState(''),[revision,setRevision]=useState(0);
  useEffect(()=>{let active=true,loading=false;
    const refresh=async()=>{if(loading||document.hidden)return;loading=true;try{const value=await api.setup(workspaceId);if(active){setData(value);setError('');}}catch(e){if(active)setError(e instanceof Error?e.message:'Setup unavailable');}finally{loading=false;}};
    void refresh();const timer=window.setInterval(()=>{void refresh();},15000);return()=>{active=false;window.clearInterval(timer);};},[workspaceId,revision]);
  const models=data?.workers.filter(w=>['planner','patch_model','advisor'].includes(w.kind));
  const missing = models?.some(worker => worker.model_configuration === 'missing');
  const settings = workspacePath(workspaceId,'settings');
  const next = data && !data.enabled_agents ? {text: 'This workspace needs an enabled agent profile.', href: workspacePath(workspaceId,'team'), label: 'Open Team'}
    : missing ? {text: 'One or more model processes report missing setup.', href: settings + '#model-settings', label: 'Open model settings'}
    : data && !data.ready_checkouts ? {text: 'Code work needs a repository checkout.', href: settings + '#repository-setup', label: 'Open repository setup'}
    : null;
  return <section className="setup-guide" aria-label="Workspace setup guide"><div className="section-heading"><h3>Prepare for the work you need</h3><button onClick={()=>setRevision(v=>v+1)}>Refresh setup</button></div>
    <ActionReadiness workspaceId={workspaceId} action="save_task" title="Manual task readiness"/>
    {error&&<p role="alert">Setup could not be refreshed: {error}. Previous observations may be stale; readiness is not assumed.</p>}
    {!data&&!error&&<p role="status">Loading recorded setup…</p>}
    {data&&!error&&next&&<p><strong>{next.text}</strong>{' '}{canManage
      ? <a href={next.href}>{next.label}</a>
      : 'Ask a workspace administrator.'}</p>}
    {data&&<details><summary>Recorded setup and worker observations</summary><ol className="setup-steps">
      <li><strong>1. Describe a goal</strong><p>A saved goal does not need a repository or running model. Request planning after model setup.</p></li>
      <li><strong>2. Configure accountable Agent profiles</strong><p>{data.enabled_agents} enabled profile(s). Profiles are business roles, not authenticated worker identities.</p><a href={workspacePath(workspaceId,'team')}>Open Team →</a></li>
      <li><strong>3. Check model processes</strong><p>An administrator configures model names and private secret files on the host. Never paste keys into goals or URLs.</p>
        <ul>{models?.map(w=><li key={w.kind}>{w.kind}: <strong>{w.model_configuration==='configured'?'Configuration reported present':w.model_configuration==='missing'?'Model configuration missing':'Configuration unknown'}</strong> · {w.observation==='observed_recently'?'recent process heartbeat':w.observation==='stale'?'heartbeat stale':'not observed'}</li>)}</ul>
        <p>Configuration and heartbeat do not verify provider connectivity, a successful model call or job progress.</p></li>
      <li><strong>4. Prepare Git only for code work</strong><p>{data.ready_checkouts} ready checkout(s) · {data.ready_worktrees} ready worktree(s). Use Repositories below to prepare an isolated worktree. Research/advice can proceed without one.</p></li>
      <li><strong>5. Review each boundary</strong><p>Plan approval, source-sharing consent, exact code acceptance and independent QA/review are separate. Worktree availability does not prove execution isolation or release readiness.</p></li>
    </ol><details><summary>Worker observations</summary><p>Observed recently means a heartbeat within 45 seconds. It is not a health guarantee. No observation means unknown, not necessarily stopped.</p>
      <ul>{data.workers.map(w=><li key={w.kind}>{w.kind}: {w.observation.replaceAll('_',' ')}{w.seen_at?' · '+new Date(w.seen_at*1000).toLocaleString():''}</li>)}</ul></details></details>}
  </section>;
}
