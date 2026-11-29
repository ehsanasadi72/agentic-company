import {useEffect, useRef, useState} from 'react';
import {ActionButton, ActionForm} from './Access';
import {api, type Checkout, type KnowledgeSource, type OrgAgent, type Project, type ReadToolKey, type StoreSite, type ToolGrant, type ToolSpec} from './api';

const readTools: {key:ReadToolKey;label:string}[] = [
  {key:'knowledge.search',label:'Search workspace knowledge'},
  {key:'knowledge.artifact_excerpt',label:'Read excerpts from imported files'},
  {key:'http.read',label:'Read an approved HTTPS URL'},
  {key:'repository.inspect',label:'Inspect a recorded repository checkout'},
  {key:'woocommerce.catalog_read',label:'Read the WooCommerce Staging catalog'},
];

export function readToolLabel(grant:ToolGrant) {
  if(grant.tool_key==='http.read'&&'url' in grant.scope)return 'Read ' + grant.scope.url;
  if(grant.tool_key==='repository.inspect'&&'revision_sha' in grant.scope)
    return 'Inspect repository commit ' + grant.scope.revision_sha.slice(0,12);
  if ('source_ids' in grant.scope && grant.scope.source_ids) {
    const action = grant.tool_key==='knowledge.artifact_excerpt' ? 'file excerpts' : 'knowledge search';
    const count = grant.scope.source_ids.length;
    return `${grant.scope.project_id ? 'Project' : 'Workspace'} ${action} · ${count} approved ${count===1?'source':'sources'}`;
  }
  return readTools.find(tool=>tool.key===grant.tool_key)?.label ?? grant.tool_key;
}

export default function ToolGrantsPanel({workspaceId,agents,onChange}:{workspaceId:string;agents:OrgAgent[];onChange?:()=>void}){
  const [agentId,setAgentId]=useState('');
  const [catalog,setCatalog]=useState<ToolSpec[]>([]);
  const [grants,setGrants]=useState<ToolGrant[]>([]);
  const [toolKey,setToolKey]=useState<ReadToolKey>('knowledge.search');
  const [approvedUrl,setApprovedUrl]=useState('');
  const [sourceIds,setSourceIds]=useState<string[]>([]);
  const [allKnowledge,setAllKnowledge]=useState(false);
  const [projectId,setProjectId]=useState('');
  const [knowledgeChoices,setKnowledgeChoices]=useState<KnowledgeSource[]>([]);
  const [projects,setProjects]=useState<Project[]>([]);
  const [knowledgeCursor,setKnowledgeCursor]=useState<string|null>(null);
  const [projectCursor,setProjectCursor]=useState<string|null>(null);
  const [catalogSites,setCatalogSites]=useState<StoreSite[]>([]);
  const [catalogSiteCursor,setCatalogSiteCursor]=useState<string|null>(null);
  const [stagingId,setStagingId]=useState('');
  const [loadingStaging,setLoadingStaging]=useState(false);
  const [stagingError,setStagingError]=useState('');
  const [loadingScope,setLoadingScope]=useState(false);
  const [scopeError,setScopeError]=useState('');
  const [checkoutId,setCheckoutId]=useState('');
  const [checkoutOptions,setCheckoutOptions]=useState<{checkout:Checkout;name:string}[]>([]);
  const [loadingCheckouts,setLoadingCheckouts]=useState(false);
  const [maxCalls,setMaxCalls]=useState(3);
  const [minutes,setMinutes]=useState(60);
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const requestId=useRef(crypto.randomUUID());
  const current=agentId||agents.find(agent=>agent.enabled)?.id||'';
  const readsKnowledge=toolKey==='knowledge.search'||toolKey==='knowledge.artifact_excerpt';
  const readsCatalog=toolKey==='woocommerce.catalog_read';

  useEffect(()=>{
    if (!current || !(readsCatalog || readsKnowledge&&!allKnowledge)) return;
    let active=true;
    setLoadingScope(true);setScopeError('');
    Promise.all([readsKnowledge?api.knowledgeSources(workspaceId):Promise.resolve({items:[],next_cursor:null}),api.projects(workspaceId)])
      .then(([sources,projectPage])=>{
        if(!active)return;
        setKnowledgeChoices(sources.items.filter(source=>source.visibility==='workspace'&&source.status==='active'));
        setProjects(projectPage.items);setKnowledgeCursor(sources.next_cursor);setProjectCursor(projectPage.next_cursor);
      })
      .catch(()=>{if(active)setScopeError('Could not load approved scope choices.');})
      .finally(()=>{if(active)setLoadingScope(false);});
    return()=>{active=false;};
  },[workspaceId,current,readsKnowledge,readsCatalog,allKnowledge]);

  useEffect(()=>{
    if(!readsCatalog||!projectId)return;
    let active=true;
    setLoadingStaging(true);setStagingError('');
    api.projectSites(workspaceId,projectId).then(page=>{
      if(active){setCatalogSites(page.items);setCatalogSiteCursor(page.next_cursor);}
    }).catch(()=>{if(active)setStagingError('Could not load Staging environments.');})
      .finally(()=>{if(active)setLoadingStaging(false);});
    return()=>{active=false;};
  },[workspaceId,readsCatalog,projectId]);

  async function loadMoreSites(){
    if(!catalogSiteCursor)return;
    setLoadingStaging(true);setStagingError('');
    try{
      const page=await api.projectSites(workspaceId,projectId,catalogSiteCursor);
      setCatalogSites(previous=>[...previous,...page.items]);setCatalogSiteCursor(page.next_cursor);
    }catch{setStagingError('Could not load more Staging environments.');}
    finally{setLoadingStaging(false);}
  }

  async function loadMore(kind:'sources'|'projects'){
    setLoadingScope(true);setScopeError('');
    try{
      if(kind==='sources'&&knowledgeCursor){
        const page=await api.knowledgeSources(workspaceId,knowledgeCursor);
        setKnowledgeChoices(previous=>[...previous,...page.items.filter(source=>source.visibility==='workspace'&&source.status==='active')]);
        setKnowledgeCursor(page.next_cursor);
      }
      if(kind==='projects'&&projectCursor){
        const page=await api.projects(workspaceId,projectCursor);
        setProjects(previous=>[...previous,...page.items]);
        setProjectCursor(page.next_cursor);
      }
    } catch {setScopeError('Could not load more scope choices.');}
    finally{setLoadingScope(false);}
  }

  useEffect(()=>{let active=true;if(!current){setGrants([]);return;}
    Promise.all([api.toolCatalog(workspaceId),api.toolGrants(workspaceId,current)])
      .then(([tools,result])=>{if(active){setCatalog(tools.items);setGrants(result.items);setError('');}})
      .catch(()=>{if(active)setError('Tool grants could not be loaded.');});
    return()=>{active=false;};
  },[workspaceId,current]);

  useEffect(()=>{
    if(toolKey!=='repository.inspect')return;
    let active=true;
    setCheckoutId('');setCheckoutOptions([]);setLoadingCheckouts(true);
    Promise.all([api.checkouts(workspaceId),api.sources(workspaceId)])
      .then(([checkouts,sources])=>{
        if(!active)return;
        setCheckoutOptions(checkouts
          .filter(checkout=>checkout.workspace_id===workspaceId&&checkout.state==='ready'&&!!checkout.revision_sha&&!!checkout.stack)
          .map(checkout=>({checkout,name:sources.find(source=>source.id===checkout.source_id)?.name??'Repository'})));
      })
      .catch(()=>{if(active)setError('Ready repository checkouts could not be loaded.');})
      .finally(()=>{if(active)setLoadingCheckouts(false);});
    return()=>{active=false;};
  },[workspaceId,toolKey]);
  const selectedCheckout=checkoutOptions.find(option=>option.checkout.id===checkoutId)?.checkout;
  const stagingOptions=catalogSites.filter(site=>site.status==='active').flatMap(site=>site.environments
    .filter(environment=>environment.status==='active'&&environment.kind==='staging').map(environment=>({site,environment})));
  const staging=stagingOptions.find(option=>option.environment.id===stagingId);
  const catalogProject=projects.find(project=>project.id===projectId);
  const catalogTarget=staging&&catalogProject?{project_id:catalogProject.id,project_version:catalogProject.version,
    site_id:staging.site.id,site_version:staging.site.version,environment_id:staging.environment.id,
    environment_version:staging.environment.version}:undefined;
  const knowledgeScopeValid = !readsKnowledge || allKnowledge || sourceIds.length > 0;
  function reviseScope(){setConfirmed(false);requestId.current=crypto.randomUUID();}
  function chooseProject(id:string){
    setProjectId(id);setCatalogSites([]);setCatalogSiteCursor(null);setStagingId('');setStagingError('');reviseScope();
  }

  async function refresh(){if(!current)return;setGrants((await api.toolGrants(workspaceId,current)).items);}
  async function create(){if(!current||!confirmed||busy||!knowledgeScopeValid||(readsCatalog&&!catalogTarget))return;setBusy(true);setError('');
    try{await api.createToolGrant(workspaceId,current,{request_id:requestId.current,
      tool_key:toolKey,max_calls:maxCalls,expires_in_minutes:minutes,
      confirm_workspace_data_to_agent:true,
      approved_url:toolKey==='http.read'?approvedUrl.trim():undefined,
      approved_checkout_id:toolKey==='repository.inspect'?selectedCheckout?.id:undefined,
      expected_checkout_sha:toolKey==='repository.inspect'?selectedCheckout?.revision_sha??undefined:undefined,
      knowledge_scope:readsKnowledge&&!allKnowledge?{source_ids:sourceIds,project_id:projectId||undefined}:undefined,
      catalog_target:readsCatalog?catalogTarget:undefined});
      await refresh();requestId.current=crypto.randomUUID();setConfirmed(false);onChange?.();
    }catch(cause){setError(cause instanceof Error?cause.message:'Grant could not be created.');}
    finally{setBusy(false);}
  }
  async function revoke(grant:ToolGrant){if(busy)return;setBusy(true);setError('');
    try{await api.revokeToolGrant(workspaceId,current,grant.id,grant.version);await refresh();onChange?.();}
    catch(cause){setError(cause instanceof Error?cause.message:'Grant could not be revoked.');}
    finally{setBusy(false);}
  }
  const available=readTools.filter(choice=>catalog.some(tool=>tool.key===choice.key&&tool.version===1&&tool.effect==='read'));
  return <section className="organization-section" aria-label="Agent tool grants">
    <h3>Internal tool access</h3>
    <p className="organization-note">Each read grant expires and has a call limit.</p>
    {error&&<p role="alert">{error}</p>}
    <ActionForm permission="manage" onSubmit={event=>{event.preventDefault();void create();}} className="organization-form">
      <label>Agent <select value={current} disabled={busy||loadingStaging||loadingScope&&(!allKnowledge&&readsKnowledge||readsCatalog)} onChange={event=>{setAgentId(event.target.value);setSourceIds([]);chooseProject('');setAllKnowledge(false);}}>
        {agents.filter(agent=>agent.enabled).map(agent=><option key={agent.id} value={agent.id}>{agent.name}</option>)}
      </select></label>
      <label>Read tool <select value={toolKey} disabled={busy||loadingStaging} onChange={event=>{
        const choice=available.find(item=>item.key===event.target.value);
        if(choice){setToolKey(choice.key);chooseProject('');}
      }}>
        {available.map(tool=><option key={tool.key} value={tool.key}>{tool.label}</option>)}
      </select></label>
      {readsKnowledge&&<>
        <label>Knowledge access <select value={allKnowledge?'all':'selected'} disabled={busy} onChange={event=>{
          setAllKnowledge(event.target.value==='all');setSourceIds([]);setProjectId('');reviseScope();
        }}>
          <option value="selected">Selected sources</option><option value="all">All Workspace knowledge</option>
        </select></label>
        {!allKnowledge&&<>
          {scopeError&&<p role="alert">{scopeError}</p>}
          <label>Project <select value={projectId} disabled={busy||loadingScope} onChange={event=>{
            setProjectId(event.target.value);reviseScope();
          }}>
            <option value="">Workspace conversations</option>
            {projects.map(project=><option key={project.id} value={project.id}>{project.name}</option>)}
          </select></label>
          {projectCursor&&<button type="button" disabled={busy||loadingScope} onClick={()=>void loadMore('projects')}>Load more projects</button>}
          <label>Add an approved source <select value="" disabled={busy||loadingScope||sourceIds.length>=32} onChange={event=>{
            const id=event.target.value;
            if(id&&!sourceIds.includes(id)&&sourceIds.length<32){setSourceIds([...sourceIds,id]);reviseScope();}
          }}>
            <option value="">{loadingScope?'Loading…':'Choose a Workspace source'}</option>
            {knowledgeChoices.filter(source=>!sourceIds.includes(source.id)).map(source=><option key={source.id} value={source.id}>{source.title}</option>)}
          </select></label>
          {knowledgeCursor&&<button type="button" disabled={busy||loadingScope} onClick={()=>void loadMore('sources')}>Load more sources</button>}
          {sourceIds.length>0&&<ul aria-label="Selected sources">{sourceIds.map(id=><li key={id}>
            <bdi>{knowledgeChoices.find(source=>source.id===id)?.title??id}</bdi>
            <button type="button" disabled={busy} onClick={()=>{setSourceIds(sourceIds.filter(source=>source!==id));reviseScope();}}>Remove</button>
          </li>)}</ul>}
        </>}
      </>}
      {readsCatalog&&<>
        {scopeError&&<p role="alert">{scopeError}</p>}
        <label className="catalog-target-picker">Catalog Project <select value={projectId} disabled={busy||loadingScope||loadingStaging}
          onChange={event=>chooseProject(event.target.value)}>
          <option value="">Choose a Project</option>
          {projects.map(project=><option key={project.id} value={project.id}>{project.name}</option>)}
        </select></label>
        {projectCursor&&<button type="button" disabled={busy||loadingScope} onClick={()=>void loadMore('projects')}>Load more projects</button>}
        {stagingError&&<p role="alert">{stagingError}</p>}
        {projectId&&<label className="catalog-target-picker">Catalog Staging environment <select value={stagingId} disabled={busy||loadingStaging}
          onChange={event=>{setStagingId(event.target.value);reviseScope();}}>
          <option value="">{loadingStaging?'Loading…':stagingOptions.length?'Choose a Staging environment':'No active Staging environment on this page'}</option>
          {stagingOptions.map(({site,environment})=><option key={environment.id} value={environment.id}>
            {site.name} · {environment.slug}
          </option>)}
        </select>{staging&&<small dir="auto">{staging.environment.origin}</small>}</label>}
        {catalogSiteCursor&&<button type="button" disabled={busy||loadingStaging} onClick={()=>void loadMoreSites()}>Load more sites</button>}
      </>}
      {toolKey==='http.read'&&<label>Exact approved URL <input type="url" maxLength={500}
        required value={approvedUrl} disabled={busy} onChange={event=>{
          setApprovedUrl(event.target.value);setConfirmed(false);requestId.current=crypto.randomUUID();
        }}/></label>}
      {toolKey==='repository.inspect'&&<label>Checkout and commit <select value={checkoutId} disabled={busy||loadingCheckouts}
        onChange={event=>{setCheckoutId(event.target.value);setConfirmed(false);requestId.current=crypto.randomUUID();}}>
        <option value="">{loadingCheckouts?'Loading checkouts…':checkoutOptions.length?'Choose a ready checkout':'No ready checkout'}</option>
        {checkoutOptions.map(({checkout,name})=><option key={checkout.id} value={checkout.id}>
          {name} · {checkout.revision_sha?.slice(0,12)}
        </option>)}
      </select></label>}
      <label>Maximum calls <input type="number" min={1} max={20} value={maxCalls} disabled={busy} onChange={event=>{setMaxCalls(Number(event.target.value));setConfirmed(false);requestId.current=crypto.randomUUID();}}/></label>
      <label>Expires in minutes <input type="number" min={1} max={1440} value={minutes} disabled={busy} onChange={event=>{setMinutes(Number(event.target.value));setConfirmed(false);requestId.current=crypto.randomUUID();}}/></label>
      <label><input type="checkbox" checked={confirmed} disabled={busy} onChange={event=>setConfirmed(event.target.checked)}/>
        {readsCatalog?' Allow this Agent to read SKUs from the selected Staging catalog':toolKey==='http.read'?' Allow this Agent to read this exact HTTPS URL':toolKey==='repository.inspect'
          ?' Allow this Agent to read stack evidence from the selected commit':!allKnowledge
          ?' Allow this Agent to read only the approved sources':' Allow this Agent to use this tool on Workspace-visible knowledge'}</label>
      <ActionButton permission="manage" type="submit" disabled={!current||!available.some(tool=>tool.key===toolKey)||!confirmed||busy||!knowledgeScopeValid||maxCalls<1||maxCalls>20||minutes<1||minutes>1440||
        (toolKey==='http.read'&&!approvedUrl.trim())||(toolKey==='repository.inspect'&&!selectedCheckout)||(readsCatalog&&!catalogTarget)}>Create read grant</ActionButton>
    </ActionForm>
    {grants.length>0&&<ul>{grants.map(grant=><li key={grant.id}>{readToolLabel(grant)} · {grant.status} · {grant.used_calls}/{grant.max_calls} calls · expires {new Date(grant.expires_at).toLocaleString()}
      {'source_ids' in grant.scope&&grant.scope.source_ids&&<details>
        <summary>Approved knowledge sources</summary>
        {grant.scope.project_id&&<p>Project <bdi>{projects.find(project=>project.id===('project_id' in grant.scope?grant.scope.project_id:undefined))?.name??grant.scope.project_id}</bdi></p>}
        <ul>{grant.scope.source_ids.map(id=><li key={id}><bdi>{knowledgeChoices.find(source=>source.id===id)?.title??id}</bdi></li>)}</ul>
      </details>}
      {grant.status==='active'&&<ActionButton permission="manage" type="button" disabled={busy} onClick={()=>void revoke(grant)}>Revoke</ActionButton>}
    </li>)}</ul>}
  </section>;
}
