import {lazy,Suspense,useEffect,useMemo,useState} from 'react';
import {api,ApiError,type Mission,type OperatingModel,type OrgAgent,type OrgRelation,type OrgTeam,type OverviewResources,type OverviewWorkProject,type WorkInboxItem} from './api';
import {agentPath,manualTaskPath,taskPath,workspacePath} from './routes';
import {relationshipLabel} from './relationshipMap';
import {Icon} from './ui/Icon';
import {UiBadge,UiEmpty,UiPanel,UiSectionState} from './ui/Primitives';
import ChunkBoundary from './ui/ChunkBoundary';
import EntityInspector from './ui/EntityInspector';
import {projectOrganization} from './features/maps/organization';
import {projectOverviewWork} from './features/maps/work';
import {overviewSearch,readOverviewQuery,type OverviewLens} from './overviewQuery';
import {resolveOverviewLens} from './overviewPreference';
import './OverviewMap.css';

const GraphViewer=lazy(()=>import('./features/maps/GraphViewer'));

type Data={agents:OrgAgent[]|null;teams:OrgTeam[]|null;relations:OrgRelation[]|null};
export default function OverviewMap({workspaceId,blueprintId,operatingModel,identityId,navigate,missions,tasks,missionLoading,missionError,taskLoading,resources,resourceLoading,onAgentSummary}:{workspaceId:string;
  blueprintId:string;operatingModel:OperatingModel;identityId:string;navigate:(path:string)=>void;missions:Mission[];tasks:WorkInboxItem[]|null;missionLoading:boolean;missionError:boolean;taskLoading:boolean;resources:OverviewResources|null;resourceLoading:boolean;
  onAgentSummary?:(agents:OrgAgent[]|null)=>void}){
  const preferenceKey=`ux1.overview-lens:${identityId}:${workspaceId}`;
  const storedLens=()=>{try{return window.localStorage.getItem(preferenceKey)}catch{return null}};
  const defaultLens=()=>resolveOverviewLens(window.location.search,storedLens(),operatingModel,blueprintId,missions.length>0||!!tasks?.length);
  const [data,setData]=useState<Data>({agents:null,teams:null,relations:null});
  const [agentFailure,setAgentFailure]=useState<'error'|'forbidden'|null>(null);
  const [loading,setLoading]=useState(true);
  const [selected,setSelected]=useState<string|null>(null);
  const [workSelected,setWorkSelected]=useState<string|null>(null);
  const [showAll,setShowAll]=useState(false);
  const [view,setView]=useState<'map'|'list'>(()=>window.matchMedia('(max-width: 620px)').matches?'list':'map');
  const [lens,setLens]=useState<OverviewLens>(defaultLens);
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    let active=true;setLoading(true);setData({agents:null,teams:null,relations:null});setAgentFailure(null);setSelected(null);setShowAll(false);
    Promise.allSettled([api.orgAgents(workspaceId),api.orgTeams(workspaceId),api.orgRelations(workspaceId)]).then(([agents,teams,relations])=>{
      if(!active)return;
      setAgentFailure(agents.status==='rejected'?(agents.reason instanceof ApiError&&agents.reason.status===403?'forbidden':'error'):null);
      onAgentSummary?.(agents.status==='fulfilled'?agents.value:null);
      setData({agents:agents.status==='fulfilled'?agents.value:null,
        teams:teams.status==='fulfilled'?teams.value:null,
        relations:relations.status==='fulfilled'?relations.value:null});setLoading(false);
    });
    return()=>{active=false};
  },[workspaceId,revision]);
  useEffect(()=>{
    const sync=()=>{const query=readOverviewQuery(window.location.search);setLens(defaultLens());
      const agentId=query.entityId?.startsWith('agent:')?query.entityId.slice(6):null;
      const validAgent=agentId&&data.agents?.some(agent=>agent.workspace_id===workspaceId&&agent.id===agentId);
      setSelected(validAgent?agentId:null);
      if(agentId&&!loading&&!validAgent){const clean=window.location.pathname+overviewSearch(defaultLens(),null);
        if(window.location.pathname+window.location.search!==clean)window.history.replaceState(null,'',clean);}
      const entityId=query.entityId;
      setWorkSelected(entityId&&(entityId.startsWith('mission:')&&missions.some(mission=>mission.workspace_id===workspaceId&&mission.id===entityId.slice(8))||
        entityId.startsWith('task:')&&tasks?.some(task=>task.id===entityId.slice(5))||
        entityId.startsWith('project:')&&resources?.work_projects?.some(project=>project.workspace_id===workspaceId&&project.id===entityId.slice(8)))?entityId:null);};
    window.addEventListener('popstate',sync);sync();return()=>window.removeEventListener('popstate',sync);
  },[workspaceId,data.agents,missions,tasks,resources,operatingModel,blueprintId,identityId,loading]);
  useEffect(()=>{
    const clear=()=>{setData({agents:null,teams:null,relations:null});setSelected(null);setWorkSelected(null);onAgentSummary?.(null);};
    const refresh=()=>{clear();setLoading(true);setRevision(value=>value+1);};
    const expire=()=>{clear();setLoading(false);setAgentFailure('forbidden');};
    window.addEventListener('agentic_company:permissions-refresh',refresh);
    window.addEventListener('agentic_company:session-expired',expire);
    return()=>{window.removeEventListener('agentic_company:permissions-refresh',refresh);window.removeEventListener('agentic_company:session-expired',expire);};
  },[workspaceId]);
  const writeQuery=(nextLens:OverviewLens,nextEntity:string|null)=>{
    const next=window.location.pathname+overviewSearch(nextLens,nextEntity);
    if(window.location.pathname+window.location.search!==next)window.history.pushState(null,'',next);
  };
  const selectedAgent=data.agents?.find(a=>a.id===selected);
  const connected=data.relations?.filter(r=>r.source_id===selected||r.target_id===selected)??[];
  const memberships=data.teams?.filter(t=>selected&&t.member_ids.includes(selected))??[];
  const agents=data.agents??[];
  const chooseAgent=(id:string|null)=>{const valid=id&&agents.some(agent=>agent.id===id)?id:null;setSelected(valid);writeQuery(lens,valid?`agent:${valid}`:null);};
  const chooseWork=(id:string|null)=>{const valid=id&&(id.startsWith('mission:')&&missions.some(mission=>mission.workspace_id===workspaceId&&mission.id===id.slice(8))||
    id.startsWith('task:')&&tasks?.some(task=>task.id===id.slice(5))||
    id.startsWith('project:')&&resources?.work_projects?.some(project=>project.workspace_id===workspaceId&&project.id===id.slice(8)))?id:null;setWorkSelected(valid);writeQuery('work',valid);};
  const chooseLens=(next:OverviewLens)=>{setLens(next);setSelected(null);setWorkSelected(null);try{window.localStorage.setItem(preferenceKey,next)}catch{/* URL still keeps this tab's choice */}writeQuery(next,null);};
  const previewAgents=useMemo(()=>{
    const degree=new Map<string,number>();
    const ids=new Set(agents.map(agent=>agent.id));
    for(const relation of data.relations??[]){if(!ids.has(relation.source_id)||!ids.has(relation.target_id))continue;
      degree.set(relation.source_id,(degree.get(relation.source_id)??0)+1);degree.set(relation.target_id,(degree.get(relation.target_id)??0)+1);}
    return agents.map((agent,index)=>({agent,index})).sort((a,b)=>(degree.get(b.agent.id)??0)-(degree.get(a.agent.id)??0)||a.index-b.index).slice(0,5).map(item=>item.agent);
  },[data]);
  const fullProjection=useMemo(()=>projectOrganization(workspaceId,agents,data.teams??[],data.relations??[]),[workspaceId,data]);
  const projection=useMemo(()=>projectOrganization(workspaceId,previewAgents,data.teams??[],data.relations??[]),[workspaceId,data,previewAgents]);
  const lensProjection=useMemo(()=>({...projection,edges:projection.edges.filter(edge=>lens==='structure'?
    edge.kind==='membership'||edge.kind==='reports_to':edge.kind!=='membership'&&edge.kind!=='reports_to')}),[projection,lens]);
  return <UiPanel className="ux-overview-map" aria-label="Workspace relationships">
    <header><div><h3>How this workspace connects</h3></div>
      <a href={workspacePath(workspaceId,lens==='work'?'tasks':'team')}>Explore {lens==='work'?'tasks':'team'} <Icon name="chevronRight"/></a></header>
    <div className="ux-map-toolbar"><div className="ux-map-lenses" role="group" aria-label="Workspace map lens"><button type="button" aria-pressed={lens==='structure'} onClick={()=>chooseLens('structure')}>Structure</button><button type="button" aria-pressed={lens==='work'} onClick={()=>chooseLens('work')}>Work</button><button type="button" aria-pressed={lens==='collaboration'} onClick={()=>chooseLens('collaboration')}>Collaboration</button></div>
      {(lens==='work'?missions.length>0||!!tasks?.length||!!resources?.work_projects?.length:agents.length>0)&&<div className="ux-map-view-controls" role="group" aria-label="Map presentation"><button type="button" aria-pressed={view==='map'} onClick={()=>setView('map')}>Map</button>
        <button type="button" aria-pressed={view==='list'} onClick={()=>setView('list')}>List</button></div>}</div>
    {lens==='work'?<OverviewWorkView workspaceId={workspaceId} navigate={navigate} missions={missions} tasks={tasks} missionLoading={missionLoading} missionError={missionError} projects={resources?.work_projects??[]} projectPreviewTruncated={!!resources?.project_preview_truncated} projectUnavailable={!resourceLoading&&(!resources||resources.work_projects===undefined)}
      taskLoading={taskLoading} selected={workSelected} onSelect={chooseWork} view={view} onView={setView}/>:
    loading?<UiSectionState state="loading"/>:data.agents===null?<UiSectionState state={agentFailure==='forbidden'?'forbidden':'error'} onRetry={agentFailure==='forbidden'?undefined:()=>setRevision(v=>v+1)}/>:
      !agents.length?<UiEmpty icon="team" title="Your team starts here" action={<a href={workspacePath(workspaceId,'team')}>Add an Agent profile</a>}>Profiles appear here after they are configured.</UiEmpty>:
      <div className={`ux-map-body ${selectedAgent?'has-selection':''}`}><div className="ux-map-structure">
        {(data.teams===null||data.relations===null||fullProjection.omittedReferences>0)&&<p className="ux-map-partial">Some relationship records are unavailable or outside this workspace.</p>}
        {view==='map'?<>
          <ChunkBoundary onFallback={()=>setView('list')}><Suspense fallback={<UiSectionState state="loading"/>}><GraphViewer projection={lensProjection} selected={selected?`agent:${selected}`:null} onSelect={id=>chooseAgent(id?.startsWith('agent:')?id.slice(6):null)} ariaLabel="Configured team membership and Agent relationships" legend="Team membership · Configured relationship"/></Suspense></ChunkBoundary>
          {agents.length>previewAgents.length&&<p className="ux-map-more">Showing {previewAgents.length} of {agents.length} profiles in this preview. <button type="button" onClick={()=>setView('list')}>View the loaded list</button></p>}</>:<>
        <div className="ux-map-workspace"><Icon name="company"/><div><strong>Workspace</strong><small>{data.teams===null?'Teams unavailable':`${data.teams.length} teams`} · {agents.length} profiles</small></div></div>
        <div className="ux-map-teams">{data.teams===null?<p>Team memberships unavailable.</p>:data.teams.length?data.teams.map(team=><div className="ux-map-team" key={team.id}>
          <Icon name="team"/><strong>{team.name}</strong><small>{team.member_ids.length} members</small></div>):<p>No teams configured yet.</p>}</div>
        <div className={`ux-map-agents ${showAll?'show-all':''}`} role="group" aria-label="Agent profiles">{agents.slice(0,12).map(agent=><button type="button" key={agent.id}
          aria-pressed={selected===agent.id} onClick={()=>chooseAgent(selected===agent.id?null:agent.id)}>
          <Icon name="agent"/><span><strong>{agent.name}</strong><small>{agent.role}</small></span>
          <UiBadge domain="profile" tone={agent.enabled?'success':'neutral'}>{agent.enabled?'Enabled':'Disabled'}</UiBadge></button>)}</div>
        {agents.length>4&&<button className="ux-map-expand" type="button" onClick={()=>setShowAll(v=>!v)}>{showAll?'Show fewer profiles':`Show all ${Math.min(agents.length,12)} profiles`}</button>}
        {agents.length>12&&<p className="ux-map-more">Showing 12 of {agents.length} profiles. <a href={workspacePath(workspaceId,'team')}>View all</a></p>}
        </>}
      </div><EntityInspector className={`ux-map-inspector ${selectedAgent?'has-selection':''}`} label="Selected Agent details" selected={!!selectedAgent} onDismiss={()=>chooseAgent(null)}>
        {selectedAgent?<><div className="ux-map-inspector-heading"><Icon name="agent"/><div><strong>{selectedAgent.name}</strong><p>{selectedAgent.role}</p></div></div>
          <UiBadge domain="profile" tone={selectedAgent.enabled?'success':'neutral'}>{selectedAgent.enabled?'Profile enabled':'Profile disabled'}</UiBadge>
          <h4>Teams</h4>{data.teams===null?<p>Membership data unavailable.</p>:<p>{memberships.length?memberships.map(t=>t.name).join(', '):'No team assignment recorded.'}</p>}
          <h4>Configured relationships</h4>{data.relations===null?<p>Relationship data unavailable.</p>:connected.length?<ul>{connected.map(r=>{
            const other=agents.find(a=>a.id===(r.source_id===selected?r.target_id:r.source_id));
            return <li key={r.id}><span>{relationshipLabel[r.kind]}</span><strong>{other?.name??'Unavailable profile'}</strong></li>;
          })}</ul>:<p>No relationships recorded.</p>}
          <a href={agentPath(workspaceId,selectedAgent.id)} onClick={event=>{if(event.button===0&&!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey){event.preventDefault();navigate(agentPath(workspaceId,selectedAgent.id));}}}>Open Agent profile</a>
        </>:<><h4>Select an Agent</h4><p>See their teams and configured relationships. Enabled profiles are configuration, not proof of a running Agent.</p></>}
      </EntityInspector></div>}
  </UiPanel>;
}

function OverviewWorkView({workspaceId,navigate,missions,tasks,missionLoading,missionError,taskLoading,projects,projectPreviewTruncated,projectUnavailable,selected,onSelect,view,onView}:{
  workspaceId:string;navigate:(path:string)=>void;missions:Mission[];tasks:WorkInboxItem[]|null;missionLoading:boolean;missionError:boolean;taskLoading:boolean;
  projects:OverviewWorkProject[];projectPreviewTruncated:boolean;projectUnavailable:boolean;
  selected:string|null;onSelect:(id:string|null)=>void;view:'map'|'list';onView:(view:'map'|'list')=>void;
}){
  const projection=useMemo(()=>projectOverviewWork(workspaceId,missionError?[]:missions,tasks??[],selected,projects),[workspaceId,missions,tasks,selected,missionError,projects]);
  const project=selected?.startsWith('project:')?projects.find(item=>item.id===selected.slice(8)):null;
  const mission=selected?.startsWith('mission:')?missions.find(item=>item.workspace_id===workspaceId&&item.id===selected.slice(8)):null;
  const task=selected?.startsWith('task:')?tasks?.find(item=>item.id===selected.slice(5)):null;
  const path=project?workspacePath(workspaceId,'projects',project.id):mission?workspacePath(workspaceId,'missions',mission.id):task?task.kind==='mission'&&task.mission_id?
    taskPath(workspaceId,task.mission_id,task.id):manualTaskPath(workspaceId,task.id):null;
  const open=(event:React.MouseEvent<HTMLAnchorElement>)=>{if(path&&event.button===0&&!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey){event.preventDefault();navigate(path);}};
  if((missionLoading||taskLoading)&&!projection.nodes.length)return <UiSectionState state="loading"/>;
  if(missionError&&tasks===null&&!taskLoading)return <UiSectionState state="error"/>;
  return <div className="ux-work-map">
    {(missionError||tasks===null&&!taskLoading||projectUnavailable)&&<p className="ux-map-partial" role="status">{missionError?'Missions unavailable. ':''}{tasks===null&&!taskLoading?'Tasks unavailable. ':''}{projectUnavailable?'Project links unavailable. ':''}Showing only loaded work.</p>}
    {projectPreviewTruncated&&<p className="ux-map-partial">Project relationship preview is limited. Open Projects for the full paginated list.</p>}
    {projection.omittedReferences>0&&<p className="ux-map-partial">Preview omits some loaded records or unresolved Mission references.</p>}
    {!projection.nodes.length?<UiEmpty icon="tasks" title="No recorded work in the loaded list" action={<a href={workspacePath(workspaceId,'tasks')}>Open tasks</a>}>
      Create a Project, Mission or Task to see its recorded relationship here.</UiEmpty>:<div className={`ux-map-body ${project||mission||task?'has-selection':''}`}><div className="ux-map-structure">
      {view==='map'?<ChunkBoundary onFallback={()=>onView('list')}><Suspense fallback={<UiSectionState state="loading"/>}><GraphViewer projection={projection} selected={selected} onSelect={onSelect}
        ariaLabel="Recorded Missions and Tasks" legend="Mission contains Task · recorded association only"/></Suspense></ChunkBoundary>:<div className="ux-work-list">
        {projection.nodes.map(node=><button type="button" key={node.id} aria-pressed={selected===node.id} onClick={()=>onSelect(selected===node.id?null:node.id)}><Icon name={node.kind==='mission'?'mission':'tasks'}/><span><strong>{node.label}</strong><small>{node.detail}</small></span></button>)}
      </div>}
      <p className="ux-map-more">This preview uses loaded Project links, Missions and the first inbox page. Open a Mission for Task prerequisites or Projects for all linked work.</p>
    </div><EntityInspector className={`ux-map-inspector ${project||mission||task?'has-selection':''}`} label="Selected work details" selected={!!(project||mission||task)} onDismiss={()=>onSelect(null)}>
      {project||mission||task?<><div className="ux-map-inspector-heading"><Icon name={project?'project':mission?'mission':'tasks'}/><div><strong>{project?.name??mission?.objective??task?.title}</strong><p>{project?'Project':mission?'Mission':'Task'}</p></div></div>
        <h4>Recorded state</h4><p>{(project?.status??mission?.state??task?.state)?.replaceAll('_',' ')}</p>
        {project&&<><h4>Linked work in preview</h4><p>{projection.edges.filter(edge=>edge.source===`project:${project.id}`).length} visible links. More may exist in Project detail.</p></>}
        {task&&<><h4>Ownership</h4><p>{task.owner_type==='agent'?'Assigned to an Agent':task.owner_is_current_user?'Assigned to you':task.owner_type==='human'?'Assigned to a person':'Unassigned'}</p>
          <h4>Mission</h4><p>{task.mission_id?missions.find(item=>item.id===task.mission_id&&item.workspace_id===workspaceId)?.objective??'Mission not in the loaded list':'Standalone task'}</p></>}
        {path&&<a href={path} onClick={open}>Open {project?'Project':mission?'Mission':'Task'} detail</a>}
      </>:<><h4>Select work</h4><p>Inspect recorded Mission and Task state. This map does not indicate a live Agent run or completed external effect.</p></>}
    </EntityInspector></div>}
  </div>;
}
