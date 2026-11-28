import type {Mission,OverviewWorkProject,WorkInboxItem} from '../../api';
import type {MapProjection} from './types';

// The inbox is a preview, not a complete Task or Project membership index.
export function projectOverviewWork(workspaceId:string,missions:Mission[],tasks:WorkInboxItem[],selected:string|null=null,projects:OverviewWorkProject[]=[]):MapProjection{
  const scopedMissions=missions.filter(mission=>mission.workspace_id===workspaceId);
  const missionIds=new Set(scopedMissions.map(mission=>mission.id));
  const projectOrder=projects.filter(project=>project.workspace_id===workspaceId);
  const chosenProject=selected?.startsWith('project:')?projectOrder.find(project=>project.id===selected.slice(8)):null;
  if(chosenProject)projectOrder.unshift(...projectOrder.splice(projectOrder.indexOf(chosenProject),1));
  const visibleProjects=projectOrder.slice(0,2);
  const projectMissionIds=new Set(visibleProjects.flatMap(project=>project.mission_ids));
  const projectTaskIds=new Set(visibleProjects.flatMap(project=>project.task_ids));
  const orderedTasks=[...tasks].sort((a,b)=>a.title.localeCompare(b.title)||a.id.localeCompare(b.id));
  const chosenTask=selected?.startsWith('task:')?orderedTasks.find(task=>task.id===selected.slice(5)):null;
  const chosenMission=selected?.startsWith('mission:')?scopedMissions.find(mission=>mission.id===selected.slice(8)):null;
  const missionOrder=[...scopedMissions].sort((a,b)=>Number(projectMissionIds.has(b.id))-Number(projectMissionIds.has(a.id))||a.objective.localeCompare(b.objective)||a.id.localeCompare(b.id));
  if(chosenMission)missionOrder.unshift(...missionOrder.splice(missionOrder.indexOf(chosenMission),1));
  if(chosenTask?.mission_id){const index=missionOrder.findIndex(mission=>mission.id===chosenTask.mission_id);if(index>0)missionOrder.unshift(...missionOrder.splice(index,1));}
  const visibleMissions=missionOrder.slice(0,visibleProjects.length?3:4);
  const visibleMissionIds=new Set(visibleMissions.map(mission=>mission.id));
  const taskOrder=orderedTasks.sort((a,b)=>Number(b.id===chosenTask?.id)-Number(a.id===chosenTask?.id)||
    Number(projectTaskIds.has(b.id))-Number(projectTaskIds.has(a.id))||
    Number(visibleMissionIds.has(b.mission_id??''))-Number(visibleMissionIds.has(a.mission_id??''))||
    a.title.localeCompare(b.title)||a.id.localeCompare(b.id));
  const visibleTasks=taskOrder.slice(0,12-visibleProjects.length-visibleMissions.length);
  const nodes:MapProjection['nodes']=[...visibleProjects.map(project=>({id:`project:${project.id}`,workspaceId,kind:'project' as const,label:project.name,detail:`Project · ${project.status}`})),
    ...visibleMissions.map(mission=>({id:`mission:${mission.id}`,workspaceId,kind:'mission' as const,label:mission.objective,detail:`Mission · ${mission.state.replaceAll('_',' ')}`})),
    ...visibleTasks.map(task=>({id:`task:${task.id}`,workspaceId,kind:'task' as const,label:task.title,detail:`Task · ${task.state.replaceAll('_',' ')}`}))];
  const visibleTaskIds=new Set(visibleTasks.map(task=>task.id));
  const edges:MapProjection['edges']=[...visibleProjects.flatMap(project=>[
    ...project.mission_ids.filter(id=>visibleMissionIds.has(id)).map(id=>({id:`project-mission:${project.id}:${id}`,source:`project:${project.id}`,target:`mission:${id}`,kind:'project_membership' as const,label:'linked to',provenance:'recorded' as const,referenceId:id})),
    ...project.task_ids.filter(id=>visibleTaskIds.has(id)).map(id=>({id:`project-task:${project.id}:${id}`,source:`project:${project.id}`,target:`task:${id}`,kind:'project_membership' as const,label:'linked to',provenance:'recorded' as const,referenceId:id})),
  ]),...visibleTasks.filter(task=>task.mission_id&&visibleMissionIds.has(task.mission_id)&&missionIds.has(task.mission_id))
    .map(task=>({id:`mission-task:${task.mission_id}:${task.id}`,source:`mission:${task.mission_id}`,target:`task:${task.id}`,kind:'mission_task' as const,label:'contains',provenance:'recorded' as const,referenceId:task.id}))];
  return {nodes,edges,omittedReferences:projects.length-visibleProjects.length+scopedMissions.length-visibleMissions.length+tasks.length-visibleTasks.length+
    visibleProjects.reduce((count,project)=>count+project.mission_ids.filter(id=>!visibleMissionIds.has(id)).length+project.task_ids.filter(id=>!visibleTaskIds.has(id)).length,0)+
    tasks.filter(task=>task.mission_id&&!missionIds.has(task.mission_id)).length};
}
