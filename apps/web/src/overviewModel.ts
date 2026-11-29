import type {Mission,OverviewResources,ReviewInbox,WorkInboxItem} from './api';
import {missionStatus} from './missionStatus.ts';
import {manualTaskPath,taskPath,workspacePath} from './routes.ts';
import {reviewLabel,reviewPath} from './reviewLinks.ts';

export type OverviewAction={kind:'review'|'mission'|'task'|'unavailable'|'continue'|'start';label:string;title:string;description:string;action:string;path:string};

export function overviewActions(workspaceId:string,input:{reviews:ReviewInbox|null;reviewLoading?:boolean;reviewForbidden?:boolean;missions:Mission[];missionError:boolean;missionLoading?:boolean;
  tasks:WorkInboxItem[]|null;taskLoading?:boolean;taskForbidden?:boolean;resources:OverviewResources|null;agentCount?:number|null;
  canEdit?:boolean;canReview?:boolean;canManage?:boolean;archived?:boolean}){
  const actions:OverviewAction[]=[];
  if(input.archived) {
    const focus: OverviewAction = {kind:'continue', label:'ARCHIVED WORKSPACE', title:'Review archived work',
      description:'Open saved plans and work evidence.', action:'Open missions', path:workspacePath(workspaceId,'missions')};
    return {focus, needsYou: actions};
  }
  for(const review of input.canReview!==false&&!input.reviewLoading&&!input.reviewForbidden?input.reviews?.items.slice(0,3)??[]:[]){
    actions.push({kind:'review',label:'DECISION WAITING',title:'A decision needs your review',description:review.title,
      action:review.review_id ? reviewLabel(review.kind) : review.task_id ? 'Review task' : 'Review mission',
      path:review.review_id ? reviewPath(workspaceId,review) : review.task_id ? taskPath(workspaceId,review.mission_id,review.task_id)
        : workspacePath(workspaceId,'missions',review.mission_id)});
  }
  if((input.canEdit!==false||input.canReview!==false)&&!input.missionError&&!input.missionLoading){
    const mission=input.missions.find(item=>item.workspace_id===workspaceId&&missionStatus(item).tone==='attention');
    if(mission)actions.push({kind:'mission',label:'NEEDS ATTENTION',title:'A mission needs your input',description:mission.objective,
      action:'Open mission',path:workspacePath(workspaceId,'missions',mission.id)});
  }
  const owned=input.canEdit!==false&&!input.taskLoading&&!input.taskForbidden?input.tasks?.filter(item=>item.owner_is_current_user&&
    (item.state==='pending'||item.state==='human_in_progress'||item.state==='needs_changes')):undefined;
  const task=owned?.find(item=>!item.unfinished_prerequisites) ?? owned?.[0];
  if(task)actions.push({kind:'task',label:task.unfinished_prerequisites ? 'NEEDS ATTENTION' : 'READY TO CONTINUE',
    title:task.unfinished_prerequisites ? 'A task is waiting for prerequisites' : 'Pick up a task',description:task.title,
    action:task.unfinished_prerequisites ? 'Inspect prerequisites' : 'Open task',
    path:task.kind==='mission'&&task.mission_id?taskPath(workspaceId,task.mission_id,task.id):manualTaskPath(workspaceId,task.id)});
  if(input.reviews===null&&!input.reviewLoading&&!input.reviewForbidden)actions.push({kind:'unavailable',label:'CHECK ACTIVITY',title:'Review status is unavailable',description:'Some decisions may be missing. Open the review inbox before relying on its status.',action:'Open reviews',path:workspacePath(workspaceId,'reviews')});
  if(input.missionError&&!input.missionLoading)actions.push({kind:'unavailable',label:'CHECK ACTIVITY',title:'Mission status is unavailable',description:'Refresh missions before relying on their status.',action:'Open missions',path:workspacePath(workspaceId,'missions')});
  if(input.tasks===null&&!input.taskLoading&&!input.taskForbidden)actions.push({kind:'unavailable',label:'CHECK ACTIVITY',title:'Task status is unavailable',description:'Refresh the Task inbox before relying on its status.',action:'Open tasks',path:workspacePath(workspaceId,'tasks')});
  const focus=actions[0]??(input.canEdit===false?{kind:'continue',label:'READ-ONLY WORKSPACE',title:'Explore recorded work',
    description:'You can inspect the current work and team with your access.',action:'Open Tasks',path:workspacePath(workspaceId,'tasks')}:
    input.agentCount===0&&input.canManage!==false?{kind:'start',label:'SET UP YOUR TEAM',title:'Start with an Agent profile',
    description:'Give an Agent a role, then check its model readiness before starting a conversation.',action:'Set up an Agent',path:workspacePath(workspaceId,'team')}:
    input.resources?.my_conversations?{
    kind:'continue',label:'READY TO CONTINUE',title:'Return to your requests',description:'Choose a conversation to see its work and latest result.',
    action:'Open conversations',path:workspacePath(workspaceId,'assistant'),
  }:{kind:'start',label:'START HERE',title:'Follow your work',description:'Track tasks, assignments and results as work begins.',
    action:'View work',path:workspacePath(workspaceId,'tasks')});
  return {focus:focus as OverviewAction,needsYou:actions.slice(0,3)};
}
