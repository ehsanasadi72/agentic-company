import type {Project,ProjectWork} from '../../api';
import type {MapProjection} from './types';

// Each ProjectWork response is already scoped to its Project by the API.
// The projection keeps a Task's canonical typed id even if it belongs to other Projects.
export function projectProjectWork(project:Project,work:ProjectWork,selected:string|null=null):MapProjection{
  const missions=[...work.missions].sort((a,b)=>a.objective.localeCompare(b.objective)||a.id.localeCompare(b.id));
  const tasks=[...work.tasks].sort((a,b)=>a.title.localeCompare(b.title)||a.id.localeCompare(b.id));
  const selectedMission=selected?.startsWith('mission:')?missions.find(item=>item.id===selected.slice(8)):null;
  const selectedTask=selected?.startsWith('task:')?tasks.find(item=>item.id===selected.slice(5)):null;
  if(selectedMission)missions.unshift(...missions.splice(missions.indexOf(selectedMission),1));
  if(selectedTask)tasks.unshift(...tasks.splice(tasks.indexOf(selectedTask),1));
  const visibleMissions=missions.slice(0,4);
  const visibleTasks=tasks.slice(0,Math.min(11-visibleMissions.length,Math.floor((18-visibleMissions.length)/2)));
  const visibleMissionIds=new Set(visibleMissions.map(item=>item.id));
  const nodes:MapProjection['nodes']=[{id:`project:${project.id}`,workspaceId:project.workspace_id,kind:'project',label:project.name,detail:`Project · ${project.status}`},
    ...visibleMissions.map(item=>({id:`mission:${item.id}`,workspaceId:project.workspace_id,kind:'mission' as const,label:item.objective,detail:`Mission · ${item.state.replaceAll('_',' ')}`})),
    ...visibleTasks.map(item=>({id:`task:${item.id}`,workspaceId:project.workspace_id,kind:'task' as const,label:item.title,detail:`Task · ${item.state.replaceAll('_',' ')}`}))];
  const root=`project:${project.id}`;
  const edges:MapProjection['edges']=[...visibleMissions.map(item=>({id:`project-mission:${project.id}:${item.id}`,source:root,target:`mission:${item.id}`,kind:'project_membership' as const,label:'linked to',provenance:'recorded' as const,referenceId:item.id})),
    ...visibleTasks.map(item=>({id:`project-task:${project.id}:${item.id}`,source:root,target:`task:${item.id}`,kind:'project_membership' as const,label:'linked to',provenance:'recorded' as const,referenceId:item.id})),
    ...visibleTasks.filter(item=>item.mission_id&&visibleMissionIds.has(item.mission_id)).map(item=>({id:`mission-task:${item.mission_id}:${item.id}`,source:`mission:${item.mission_id}`,target:`task:${item.id}`,kind:'mission_task' as const,label:'contains',provenance:'recorded' as const,referenceId:item.id}))];
  return {nodes,edges,omittedReferences:work.missions.length-visibleMissions.length+work.tasks.length-visibleTasks.length};
}
