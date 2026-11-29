import type {OrgAgent,OrgCollaboration,OrgRelation} from '../../api';

export function scopedCollaboration(workspaceId:string,agents:OrgAgent[],relations:OrgRelation[],requests:OrgCollaboration[]){
  const ids=new Set(agents.filter(agent=>agent.workspace_id===workspaceId).map(agent=>agent.id));
  const configured=relations.filter(relation=>relation.kind!=='reports_to'&&ids.has(relation.source_id)&&ids.has(relation.target_id));
  const recorded=requests.filter(request=>ids.has(request.from_agent_id)&&ids.has(request.to_agent_id));
  return {configured,recorded,omitted:relations.filter(relation=>relation.kind!=='reports_to').length-configured.length+requests.length-recorded.length};
}
