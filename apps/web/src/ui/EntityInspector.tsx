import {useEffect,useRef,useState,type ReactNode} from 'react';
import './EntityInspector.css';
import {UiDrawer} from './Primitives';

export default function EntityInspector({selected,onDismiss,label,className='',children}:{selected:boolean;onDismiss:()=>void;label:string;className?:string;children:ReactNode}){
  const [compact,setCompact]=useState(()=>window.matchMedia('(max-width: 1160px)').matches);
  const dialog=useRef<HTMLDialogElement>(null);
  const dismiss=useRef(onDismiss);
  const programmaticClose=useRef(false);
  dismiss.current=onDismiss;
  useEffect(()=>{const media=window.matchMedia('(max-width: 1160px)');const update=()=>setCompact(media.matches);
    media.addEventListener('change',update);return()=>media.removeEventListener('change',update);},[]);
  useEffect(()=>{
    if(!compact)return;
    const target=dialog.current;
    if(!target)return;
    if(selected&&!target.open)target.showModal();
    if(!selected&&target.open){programmaticClose.current=true;target.close();}
  },[compact,selected]);
  if(!compact)return selected?<aside className={className} aria-label={label}><button type="button" className="ux-inspector-dismiss" onClick={onDismiss} aria-label="Close details">Close</button>{children}</aside>:null;
  return <UiDrawer ref={dialog} className="ux-entity-inspector-dialog" aria-label={label}
    onClose={()=>{if(programmaticClose.current){programmaticClose.current=false;return;}dismiss.current();}}>
    <div className="ux-entity-inspector-top"><span>Selected record</span><button type="button" onClick={()=>dialog.current?.close()} aria-label="Close details">Close</button></div>
    <div className={className}>{children}</div>
  </UiDrawer>;
}
