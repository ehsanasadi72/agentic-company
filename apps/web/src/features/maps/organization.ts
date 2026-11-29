import type {OrgAgent,OrgRelation,OrgTeam} from '../../api';
import type {MapProjection} from './types';

const relationLabels:Record<OrgRelation['kind'],string>={reports_to:'reports to',consults:'consults',delegates_to:'delegates to',escalates_to:'escalates to',reviews_for:'reviews for',peers:'peers with'};

export function projectOrganization(workspaceId:string,agents:OrgAgent[],teams:OrgTeam[],relations:OrgRelation[]):MapProjection{
  const scopedAgents=agents.filter(agent=>agent.workspace_id===workspaceId);
  const scopedTeams=teams.filter(team=>team.workspace_id===workspaceId);
  const agentIds=new Set(scopedAgents.map(agent=>agent.id));
  const nodes:MapProjection['nodes']=[...scopedTeams.map(team=>({id:`team:${team.id}`,workspaceId,kind:'team' as const,label:team.name,detail:'Team'})),
    ...scopedAgents.map(agent=>({id:`agent:${agent.id}`,workspaceId,kind:'agent' as const,label:agent.name,detail:agent.role,enabled:agent.enabled}))];
  const edges:MapProjection['edges']=[];
  let omittedReferences=0;
  for(const team of scopedTeams){
    for(const memberId of new Set(team.member_ids)){
      if(agentIds.has(memberId))edges.push({id:`member:${team.id}:${memberId}`,source:`team:${team.id}`,target:`agent:${memberId}`,kind:'membership',label:'member',provenance:'configured',referenceId:`${team.id}:${memberId}`});
      else omittedReferences++;
    }
  }
  for(const relation of relations){
    if(agentIds.has(relation.source_id)&&agentIds.has(relation.target_id))edges.push({id:`relation:${relation.id}`,source:`agent:${relation.source_id}`,target:`agent:${relation.target_id}`,kind:relation.kind,label:relationLabels[relation.kind],provenance:'configured',referenceId:relation.id});
    else omittedReferences++;
  }
  return {nodes,edges,omittedReferences};
}
