import {useEffect,useState,type MouseEvent} from 'react';
import {api,ApiError,type AgentModelBinding,type OrgAgent,type OrgRelation,type OrgTeam,type SkillSummary,type ToolGrant} from './api';
import AgentConfiguration, {modelStatus} from './AgentConfiguration';
import ResourceHistory from './ResourceHistory';
import {newAgentConversationPath,parseRoute,taskPath,workspacePath} from './routes';
import {relationshipLabel} from './relationshipMap';
import {Icon} from './ui/Icon';
import {UiBadge,UiPanel,UiSectionState} from './ui/Primitives';
import {useAccess} from './Access';
import './AgentDetail.css';

type Data={agents:OrgAgent[]|null;teams:OrgTeam[]|null;relations:OrgRelation[]|null;
  binding:AgentModelBinding|null;skills:SkillSummary[]|null;grants:ToolGrant[]|null;forbidden:boolean};
const emptyData: Data={agents:null,teams:null,relations:null,binding:null,skills:null,grants:null,forbidden:false};

export default function AgentDetail({workspaceId,agentId,initialView,navigate}:{workspaceId:string;agentId:string;initialView?:'configuration';navigate:(path:string)=>void}){
  const canManage=useAccess()?.manage===true;
  const [data,setData]=useState<Data>(emptyData);
  const [loading,setLoading]=useState(true);
  const [revision,setRevision]=useState(0);
  const [view,setView]=useState<'overview'|'configuration'|'relationships'|'history'>(initialView ?? 'overview');
  useEffect(() => {setView(initialView ?? 'overview');}, [initialView]);
  useEffect(()=>{let active=true;setLoading(true);setData(emptyData);
    Promise.allSettled([api.orgAgents(workspaceId),api.orgTeams(workspaceId),api.orgRelations(workspaceId),
      canManage?api.agentModelBinding(workspaceId,agentId,true):Promise.resolve(null),
      canManage?api.toolGrants(workspaceId,agentId):Promise.resolve(null),api.skills(workspaceId)]).then(([agents,teams,relations,binding,grants,skills])=>{
      if(!active)return;
      setData({agents:agents.status==='fulfilled'?agents.value:null,teams:teams.status==='fulfilled'?teams.value:null,
        relations:relations.status==='fulfilled'?relations.value:null,
        binding:binding.status==='fulfilled'&&binding.value?.agent_id===agentId?binding.value:null,
        grants:grants.status==='fulfilled'&&grants.value?.items.every(grant=>grant.agent_id===agentId)?grants.value.items:null,
        skills:skills.status==='fulfilled'?skills.value:null,
        forbidden:agents.status==='rejected'&&agents.reason instanceof ApiError&&agents.reason.status===403});setLoading(false);
    });return()=>{active=false;};
  },[workspaceId,agentId,revision,canManage]);
  const open=(path:string)=>(event:MouseEvent<HTMLAnchorElement>)=>{
    if(event.button===0&&!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey){event.preventDefault();navigate(path);}
  };
  const back=workspacePath(workspaceId,'team');
  const query = new URLSearchParams(window.location.search);
  const possibleTask = query.get('task') && query.get('mission')
    ? taskPath(workspaceId, query.get('mission')!, query.get('task')!) : null;
  const returnToTask = possibleTask && parseRoute(possibleTask).screen === 'workspace' ? possibleTask : null;
  const agent=data.agents?.find(item=>item.id===agentId);
  const teams=data.teams?.filter(team=>team.member_ids.includes(agentId));
  const relations=data.relations?.filter(relation=>relation.source_id===agentId||relation.target_id===agentId);
  return <section className="ux-agent-detail" aria-label="Agent profile">
    {returnToTask && <a className="workspace-back-link" href={returnToTask} onClick={open(returnToTask)}>← Back to task</a>}
    <a className="workspace-back-link" href={back} onClick={open(back)}>← Team</a>
    {loading?<UiSectionState state="loading"/>:data.agents===null?<UiSectionState state={data.forbidden?'forbidden':'error'} onRetry={()=>setRevision(value=>value+1)}/>:
      !agent?<UiPanel><h2>Agent unavailable</h2><p>This profile is not available in the current workspace.</p><a href={back} onClick={open(back)}>Return to Team</a></UiPanel>:
      <><UiPanel className="ux-agent-profile"><div className="ux-agent-profile-main"><span className="ux-agent-avatar"><Icon name="agent" size={28}/></span><div>
        <h2 dir="auto">{agent.name}</h2><p dir="auto">{agent.role}</p></div></div>
        <UiBadge tone={agent.enabled?'success':'neutral'}>{agent.enabled?'Enabled profile':'Disabled profile'}</UiBadge>
        <p role="status">{modelStatus(agent.enabled,canManage,data.binding)}</p>
        {agent.enabled&&<a className="ux-agent-chat" href={newAgentConversationPath(workspaceId,agent.id)} onClick={open(newAgentConversationPath(workspaceId,agent.id))}><Icon name="chat"/> Start a conversation</a>}
      </UiPanel>
      <nav className="ux-agent-views" aria-label="Agent profile sections">{(['overview','configuration','relationships','history'] as const).map(item=><button key={item} type="button" aria-pressed={view===item} onClick={()=>setView(item)}>{item[0].toUpperCase()+item.slice(1)}</button>)}</nav>
      {view==='overview'&&<div className="ux-agent-detail-grid"><UiPanel><h3>Membership</h3>{data.teams===null?<p>Team data unavailable.</p>:teams?.length?<ul>{teams.map(team=><li key={team.id}>{team.name}</li>)}</ul>:<p>No team assignment recorded.</p>}
        <h3>Capabilities</h3><p>{agent.capabilities.length?agent.capabilities.join(' · '):'None recorded.'}</p></UiPanel>
      <UiPanel><h3>Related work</h3><p>Tasks keep their own accountable owner. Open the scoped Work inbox to find this Agent’s assigned work.</p><a href={workspacePath(workspaceId,'tasks')} onClick={open(workspacePath(workspaceId,'tasks'))}>Open Work inbox</a></UiPanel></div>}
      {view==='relationships'&&<div className="ux-agent-detail-grid"><UiPanel><h3>Configured relationships</h3>{data.relations===null?<p>Relationship data unavailable.</p>:relations?.length?<ul>{relations.map(relation=>{
        const otherId=relation.source_id===agentId?relation.target_id:relation.source_id;
        const other=data.agents?.find(item=>item.id===otherId);
        return <li key={relation.id}><small>{relation.source_id===agentId?'Outgoing':'Incoming'} · {relationshipLabel[relation.kind]}</small>
          <strong>{other?.name??'Unavailable profile'}</strong></li>;
      })}</ul>:<p>No configured relationships.</p>}</UiPanel><UiPanel><h3>Recorded collaboration</h3><p>Configured edges do not prove that a consultation or delegation happened. Open related Tasks for recorded interactions and evidence.</p><a href={workspacePath(workspaceId,'tasks')} onClick={open(workspacePath(workspaceId,'tasks'))}>Open Work inbox</a></UiPanel></div>}
      {view==='history'&&<ResourceHistory key={workspaceId+':'+agentId} workspaceId={workspaceId} resourceId={agentId} kind="agent"/>}
      {view==='configuration'&&<AgentConfiguration workspaceId={workspaceId} agent={agent}
        binding={canManage?data.binding:null} skills={data.skills} grants={data.grants} canManage={canManage}
        onRefresh={()=>setRevision(value=>value+1)}/>}</>}
  </section>;
}
