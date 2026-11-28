import type {MissionTask} from '../../api';
import type {MapProjection} from './types';

export function projectTaskDependencies(workspaceId:string,missionId:string,tasks:MissionTask[]):MapProjection|null{
  const scoped=tasks.filter(task=>task.workspace_id===workspaceId&&task.mission_id===missionId);
  if(scoped.length>80)return null;
  const byId=new Map(scoped.map(task=>[task.id,task]));
  if(byId.size!==scoped.length)return null;
  const visiting=new Set<string>();
  const visited=new Set<string>();
  function valid(id:string):boolean{
    if(visited.has(id))return true;
    if(visiting.has(id))return false;
    const task=byId.get(id);if(!task)return false;
    visiting.add(id);
    for(const prerequisite of task.prerequisite_ids)if(!valid(prerequisite))return false;
    visiting.delete(id);visited.add(id);return true;
  }
  for(const task of scoped)if(!valid(task.id))return null;
  return {nodes:scoped.map(task=>({id:`task:${task.id}`,workspaceId,kind:'task',label:task.title,detail:`${task.task_key} · ${task.state.replaceAll('_',' ')}`})),
    edges:scoped.flatMap(task=>task.prerequisite_ids.map(id=>({id:`prerequisite:${id}:${task.id}`,source:`task:${id}`,target:`task:${task.id}`,kind:'prerequisite',label:'before',provenance:'recorded' as const,referenceId:task.id}))),
    omittedReferences:tasks.length-scoped.length};
}
