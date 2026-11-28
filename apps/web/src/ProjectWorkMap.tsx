import {lazy,Suspense,useMemo,useState,type MouseEvent} from 'react';
import type {Project,ProjectWork} from './api';
import {manualTaskPath,taskPath,workspacePath} from './routes';
import {projectProjectWork} from './features/maps/projectWork';
import ChunkBoundary from './ui/ChunkBoundary';
import EntityInspector from './ui/EntityInspector';
import {UiSectionState} from './ui/Primitives';
import './ProjectWorkMap.css';

const GraphViewer=lazy(()=>import('./features/maps/GraphViewer'));

export default function ProjectWorkMap({workspaceId,project,work,navigate,onList}:{workspaceId:string;project:Project;work:ProjectWork;
  navigate:(path:string)=>void;onList:()=>void}){
  const [selected,setSelected]=useState<string|null>(null);
  const projection=useMemo(()=>projectProjectWork(project,work,selected),[project,work,selected]);
  const mission=selected?.startsWith('mission:')?work.missions.find(item=>item.id===selected.slice(8)):null;
  const task=selected?.startsWith('task:')?work.tasks.find(item=>item.id===selected.slice(5)):null;
  const path=mission?workspacePath(workspaceId,'missions',mission.id):task?task.mission_id?
    taskPath(workspaceId,task.mission_id,task.id):manualTaskPath(workspaceId,task.id):null;
  const open=(event:MouseEvent<HTMLAnchorElement>)=>{if(path&&event.button===0&&!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey){event.preventDefault();navigate(path);}};
  return <div className="ux-project-work-map"><div className="ux-project-map-layout"><ChunkBoundary onFallback={onList}>
    <Suspense fallback={<UiSectionState state="loading"/>}><GraphViewer projection={projection} selected={selected} onSelect={setSelected}
      ariaLabel="Project links to recorded Missions and Tasks" legend="Muted link: Project membership · Arrow: Mission contains Task" searchable/></Suspense></ChunkBoundary>
    <EntityInspector className="ux-project-work-inspector" label="Selected Project work" selected={!!(mission||task)} onDismiss={()=>setSelected(null)}>
      {mission||task?<><h4>{mission?.objective??task?.title}</h4><p>{mission?'Mission':'Task'} · {(mission?.state??task?.state)?.replaceAll('_',' ')}</p>
        <p>{mission?'Explicitly linked to this Project.':task?.mission_id?'Explicitly linked to this Project; Mission association is recorded separately.':'Explicitly linked standalone Task.'}</p>
        {path&&<a href={path} onClick={open}>Open {mission?'Mission':'Task'} detail</a>}</>:<><h4>{project.name}</h4><p>Only work explicitly linked to this Project appears here. Links do not change ownership or start an Agent.</p></>}
    </EntityInspector></div>
    {(projection.omittedReferences>0||work.next_mission_cursor||work.next_task_cursor)&&<p role="status">This map shows up to 11 loaded links. Open List to load more linked work.</p>}
  </div>;
}
