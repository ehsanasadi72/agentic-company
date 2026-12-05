import {useEffect,useLayoutEffect,useRef,useState} from 'react';
import {ActionButton,useAccess} from './Access';
import {api,type ExternalOperation,type PreparedReview,type ReviewContext,type ReviewSnapshot,
  type ReviewSurface,type ReviewAppResource} from './api';

const CATALOG='https://a2ui.org/specification/v0_9_1/catalogs/basic/catalog.json';
const SID=/^review-[a-f0-9]{64}$/;
const SHA=/^[a-f0-9]{64}$/;
const object=(value:unknown):value is Record<string,unknown>=>!!value&&typeof value==='object'&&!Array.isArray(value);
const keys=(value:Record<string,unknown>,expected:string[])=>Object.keys(value).sort().join('|')===[...expected].sort().join('|');
const context=(op:ExternalOperation):ReviewContext=>({operation_id:op.id,expected_version:op.version,proposal_sha256:op.proposal_sha256});
const matches=(value:unknown,expected:ReviewContext)=>object(value)&&value.operation_id===expected.operation_id
  &&value.expected_version===expected.expected_version&&value.proposal_sha256===expected.proposal_sha256;
const exactContext=(value:unknown,expected:ReviewContext)=>object(value)&&keys(value,['operation_id','expected_version','proposal_sha256'])&&matches(value,expected);
const snapshotMatches=(value:ReviewSnapshot,op:ExternalOperation)=>matches(value,context(op))
  &&value.state==='proposed'&&value.approved_or_dispatched===false
  &&value.origin===op.origin&&value.resource_id===op.resource_id&&value.proposed_value===op.label
  &&value.expected_revision===op.expected_revision&&value.environment_version===op.environment_version
  &&value.tool_key===(op.tool_key??'draft.label.set');
const preparedMatches=(value:PreparedReview,expected:ReviewContext)=>matches(value,expected)
  &&value.review_ready===true&&value.approved_or_dispatched===false&&value.native_confirmation_required===true;

type SurfaceModel={id:string;texts:string[];button:string};
function parseSurface(result:ReviewSurface,op:ExternalOperation):SurfaceModel{
  if(!snapshotMatches(result.snapshot,op)||!Array.isArray(result.messages)||result.messages.length!==2)
    throw Error('Review surface no longer matches the operation.');
  const [a,b]=result.messages;
  if(!object(a)||!object(b)||!keys(a,['version','createSurface'])||!keys(b,['version','updateComponents'])
    ||a.version!=='v0.9.1'||b.version!=='v0.9.1'||!object(a.createSurface)||!object(b.updateComponents))
    throw Error('Unsupported review surface.');
  const created=a.createSurface,updated=b.updateComponents,id=created.surfaceId;
  if(!keys(created,['surfaceId','catalogId','sendDataModel'])||typeof id!=='string'||!SID.test(id)
    ||created.catalogId!==CATALOG||created.sendDataModel!==false||updated.surfaceId!==id
    ||!keys(updated,['surfaceId','components'])||!Array.isArray(updated.components)||updated.components.length!==9)
    throw Error('Unsupported review surface.');
  const map=new Map<string,Record<string,unknown>>();
  for(const node of updated.components){
    if(!object(node)||typeof node.id!=='string'||map.has(node.id))throw Error('Invalid review component.');
    map.set(node.id,node);
  }
  const order=['title','target','resource','value','digest','prepare','boundary'];
  const root=map.get('root'),button=map.get('prepare');
  if(!root||!keys(root,['id','component','children'])||root.component!=='Column'
    ||JSON.stringify(root.children)!==JSON.stringify(order)||!button||!keys(button,['id','component','child','action'])
    ||button.component!=='Button'||button.child!=='prepare-label'||!object(button.action)||!keys(button.action,['event'])
    ||!object(button.action.event)||!keys(button.action.event,['name','context'])
    ||button.action.event.name!=='prepare_native_review'||!exactContext(button.action.event.context,context(op)))
    throw Error('Unsupported review action.');
  const expected:Record<string,string>={title:'Review exact Staging proposal',target:'Target: '+op.origin,
    resource:'Draft '+op.resource_id+' · revision '+op.expected_revision,value:'Proposed value: '+op.label,
    digest:'Proposal SHA-256: '+op.proposal_sha256,'prepare-label':'Prepare native review',
    boundary:'Preparation does not approve or dispatch this effect.'};
  for(const [name,text] of Object.entries(expected)){
    const node=map.get(name);
    if(!node||!keys(node,name==='title'?['id','component','text','variant']:['id','component','text'])
      ||node.component!=='Text'||node.text!==text||name==='title'&&node.variant!=='h3')
      throw Error('Unsupported review component or changed text.');
  }
  return {id,texts:order.filter(name=>name!=='prepare').map(name=>expected[name]),button:expected['prepare-label']};
}

function AppFrame({resource,operation,onPrepare}:{resource:ReviewAppResource;operation:ExternalOperation;
  onPrepare:(id:string)=>Promise<PreparedReview>}){
  const iframe=useRef<HTMLIFrameElement|null>(null);
  const latestPrepare=useRef(onPrepare);
  useLayoutEffect(()=>{latestPrepare.current=onPrepare;},[onPrepare]);
  useLayoutEffect(()=>{
    let live=true,ready=false,negotiated=false,busy=false;
    const expected=context(operation);
    function send(message:unknown){if(live)iframe.current?.contentWindow?.postMessage(message,'*');}
    const receive=(event:MessageEvent)=>{
      if(!live||event.source!==iframe.current?.contentWindow||event.origin!=='null'||!object(event.data)
        ||event.data.jsonrpc!=='2.0')return;
      const msg=event.data,params=msg.params;
      if(!ready&&msg.method==='ui/initialize'&&typeof msg.id==='string'&&msg.id.length<=128
        &&object(params)&&params.protocolVersion==='2026-01-26'){
        negotiated=true;
        send({jsonrpc:'2.0',id:msg.id,result:{protocolVersion:'2026-01-26',hostCapabilities:{},
          hostInfo:{name:'agentic-company-native-review',version:'1.0.0'},hostContext:{}}});
        return;
      }
      if(!ready&&negotiated&&msg.method==='ui/notifications/initialized'&&!('id' in msg)){
        ready=true;
        send({jsonrpc:'2.0',method:'ui/notifications/tool-input',params:{arguments:{}}});
        send({jsonrpc:'2.0',method:'ui/notifications/tool-result',params:{
          content:[{type:'text',text:'Exact current native proposal snapshot.'}],
          structuredContent:resource.snapshot,isError:false}});
        return;
      }
      if(typeof msg.id!=='string'||msg.id.length>128)return;
      const id=msg.id;
      if(!ready||busy||msg.method!=='tools/call'||!object(params)||!keys(params,['name','arguments'])
        ||params.name!=='native.prepare_staging_review'||!exactContext(params.arguments,expected)){
        send({jsonrpc:'2.0',id,error:{code:-32601,message:'Capability unavailable'}});return;
      }
      busy=true;
      void latestPrepare.current(resource.surface_id).then(value=>{
        if(live)send({jsonrpc:'2.0',id,result:{content:[{type:'text',text:'Native review prepared; separate confirmation required.'}],
          structuredContent:value,isError:false}});
      }).catch(()=>{if(live)send({jsonrpc:'2.0',id,error:{code:-32000,message:'Current review unavailable'}});})
        .finally(()=>{busy=false;});
    };
    window.addEventListener('message',receive);
    return()=>{live=false;window.removeEventListener('message',receive);};
  },[resource,operation]);
  return <iframe ref={iframe} title="Sandboxed native staging review" sandbox="allow-scripts" referrerPolicy="no-referrer"
    srcDoc={resource.html} style={{width:'100%',minHeight:280,border:'1px solid currentColor',borderRadius:8}}/>;
}

export default function OperationReviewSurface({workspaceId,projectId,operation,busy,onApprove}:{
  workspaceId:string;projectId:string;operation:ExternalOperation;busy:boolean;onApprove:()=>void;
}){
  const access=useAccess();
  if(!access?.review)return null;
  return <ReviewSurfacePanel key={workspaceId+':'+projectId+':'+operation.id+':'+operation.version+':'+operation.proposal_sha256}
    workspaceId={workspaceId} projectId={projectId} operation={operation} busy={busy} onApprove={onApprove}
    appEnabled={access.mode!=='local'}/>;
}

function ReviewSurfacePanel({workspaceId,projectId,operation,busy,onApprove,appEnabled}:{
  workspaceId:string;projectId:string;operation:ExternalOperation;busy:boolean;onApprove:()=>void;appEnabled:boolean;
}){
  const [surface,setSurface]=useState<SurfaceModel|null>(null);
  const [app,setApp]=useState<ReviewAppResource|null>(null);
  const [prepared,setPrepared]=useState<PreparedReview|null>(null);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(false);
  const live=useRef(true);
  const pending=useRef(false);
  useEffect(()=>{live.current=true;return()=>{live.current=false;};},[]);
  const expected=context(operation);
  async function load(kind:'a2ui'|'app'){
    if(pending.current||busy)return;
    pending.current=true;setLoading(true);setError('');setPrepared(null);setApp(null);setSurface(null);
    try{
      if(kind==='a2ui'){
        const value=parseSurface(await api.operationReviewSurface(workspaceId,projectId,operation.id),operation);
        if(live.current)setSurface(value);
      }else{
        const value=await api.operationReviewApp(workspaceId,projectId,operation.id);
        if(value.uri!=='ui://agentic-company/staging-review-v1.html'||value.mime_type!=='text/html;profile=mcp-app'
          ||typeof value.html!=='string'||value.html.length>32768||!SHA.test(value.sha256)
          ||!SID.test(value.surface_id)||!snapshotMatches(value.snapshot,operation))
          throw Error('Unsupported or stale review app.');
        const bytes=new TextEncoder().encode(value.html);
        const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(n=>n.toString(16).padStart(2,'0')).join('');
        if(digest!==value.sha256)throw Error('Review app integrity changed.');
        if(live.current)setApp(value);
      }
    }catch(cause){if(live.current)setError(cause instanceof Error?cause.message:'Review preview unavailable.');}
    finally{pending.current=false;if(live.current)setLoading(false);}
  }
  async function prepare(id:string):Promise<PreparedReview>{
    if(!SID.test(id)||pending.current||busy||!live.current)throw Error('Review surface unavailable.');
    pending.current=true;setLoading(true);setError('');setPrepared(null);
    try{
      const value=await api.prepareOperationReview(workspaceId,projectId,operation.id,{version:'v0.9.1',
        action:{name:'prepare_native_review',surfaceId:id,sourceComponentId:'prepare',timestamp:new Date().toISOString(),context:expected}});
      if(!live.current||!preparedMatches(value,expected))throw Error('Review proposal changed.');
      setPrepared(value);return value;
    }catch(cause){
      if(live.current)setError(cause instanceof Error?cause.message:'Review preparation unavailable.');
      throw cause;
    }finally{pending.current=false;if(live.current)setLoading(false);}
  }
  return <details>
    <summary>Optional review surfaces</summary>
    <p className="quiet">Both previews are non-executing. A separate native confirmation is required.</p>
    <button type="button" disabled={loading||busy} onClick={()=>void load('a2ui')}>Load A2UI review</button>
    {appEnabled&&<button type="button" disabled={loading||busy} onClick={()=>void load('app')}>Load sandboxed MCP App</button>}
    {error&&<p role="alert">{error}</p>}
    {surface&&<section aria-label="A2UI review">
      {surface.texts.map((text,i)=><p key={i} style={{overflowWrap:'anywhere'}}>{text}</p>)}
      <button type="button" disabled={loading||busy} onClick={()=>void prepare(surface.id).catch(()=>{})}>{surface.button}</button>
    </section>}
    {app&&<AppFrame resource={app} operation={operation} onPrepare={prepare}/>}
    {prepared&&preparedMatches(prepared,expected)&&<div role="status">
      <p>Exact native review prepared. No effect has been approved or dispatched.</p>
      <ActionButton permission="review" type="button" disabled={loading||busy} onClick={onApprove}>Confirm in native review</ActionButton>
    </div>}
  </details>;
}
