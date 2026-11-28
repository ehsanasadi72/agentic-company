import {useRef,useState,type MouseEvent} from 'react';
import {workspacePath} from '../routes';
import type {WorkspaceTab} from '../routes';
import {workspaceAreas,workspaceSections} from '../workspaceNavigation';
import {Icon} from '../ui/Icon';
import {UiDrawer} from '../ui/Primitives';

const main = workspaceAreas.filter(({tab}) => tab === 'overview' || tab === 'assistant' || tab === 'tasks' || tab === 'projects');
const more = workspaceSections.filter(section => !main.some(primary => primary.tab === section.tab));
export default function MobileWorkspaceNav({workspaceId,active,navigate}:{workspaceId:string;active:WorkspaceTab;navigate:(path:string)=>void}){
  const dialog=useRef<HTMLDialogElement>(null);const trigger=useRef<HTMLButtonElement>(null);
  const navigating=useRef(false);
  const [isOpen,setIsOpen]=useState(false);
  const activeSection = workspaceSections.find(section => section.tab === active);
  const isMoreCurrent = main.every(section => section.area !== activeSection?.area);
  const go=(tab:WorkspaceTab,event:MouseEvent<HTMLAnchorElement>)=>{
    if(event.button||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    event.preventDefault();navigating.current=true;dialog.current?.close();navigate(workspacePath(workspaceId,tab));
  };
  return <>
    <nav className="ux-mobile-nav" aria-label="Workspace navigation">{main.map(({tab,icon,label,area})=><a key={tab} data-area={area} href={workspacePath(workspaceId,tab)} onClick={e=>go(tab,e)} aria-current={active===tab?'page':activeSection?.area===area?'true':undefined}><Icon name={icon}/><span>{label}</span></a>)}
      <button ref={trigger} type="button" onClick={()=>{navigating.current=false;setIsOpen(true);dialog.current?.showModal()}} aria-label="More workspace sections" aria-haspopup="dialog" aria-expanded={isOpen} aria-current={isMoreCurrent?'true':undefined}><Icon name="menu"/><span>More</span></button></nav>
    <UiDrawer ref={dialog} returnFocusRef={trigger} shouldReturnFocus={()=>!navigating.current} className="ux-mobile-nav-dialog" aria-label="More workspace sections" onClose={()=>{navigating.current=false;setIsOpen(false);}}>
      <div className="ux-mobile-nav-dialog-head"><strong>Workspace sections</strong><button type="button" onClick={()=>dialog.current?.close()} aria-label="Close sections"><Icon name="close"/></button></div>
      {more.map(({tab,label})=><a key={tab} href={workspacePath(workspaceId,tab)} onClick={e=>go(tab,e)} aria-current={active===tab?'page':undefined}>{tab === 'reviews' ? 'Decisions' : label}</a>)}
    </UiDrawer>
  </>;
}
