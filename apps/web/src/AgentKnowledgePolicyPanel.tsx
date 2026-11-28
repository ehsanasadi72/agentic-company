import {useEffect,useState} from 'react';
import {ActionButton} from './Access';
import {api,type AgentKnowledgePolicyView,type KnowledgeSource,type Project} from './api';

export default function AgentKnowledgePolicyPanel({workspaceId,agentId}:{workspaceId:string;agentId:string}){
  const [project,setProject]=useState('');
  const [sources,setSources]=useState<KnowledgeSource[]>([]);
  const [projects,setProjects]=useState<Project[]>([]);
  const [sourceCursor,setSourceCursor]=useState<string|null>(null);
  const [projectCursor,setProjectCursor]=useState<string|null>(null);
  const [view,setView]=useState<AgentKnowledgePolicyView|null>(null);
  const [sourceIds,setSourceIds]=useState<string[]>([]);
  const [suggest,setSuggest]=useState(false);
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState('');
  const [error,setError]=useState('');
  const [reload,setReload]=useState(0);

  useEffect(()=>{
    let current=true;
    Promise.all([api.knowledgeSources(workspaceId),api.projects(workspaceId)]).then(([sourcePage,projectPage])=>{
      if(!current)return;
      setSources(sourcePage.items.filter(source=>source.visibility==='workspace'));
      setSourceCursor(sourcePage.next_cursor);
      setProjects(projectPage.items);setProjectCursor(projectPage.next_cursor);
    }).catch(()=>{if(current)setError('Could not load Knowledge sources and Projects.');});
    return()=>{current=false;};
  },[workspaceId]);

  function show(next:AgentKnowledgePolicyView){
    setView(next);setSourceIds(next.policy?.source_ids??[]);setSuggest(next.policy?.suggest_references??false);
  }

  useEffect(()=>{
    let current=true;
    api.agentKnowledgePolicy(workspaceId,agentId,project).then(next=>{if(current)show(next);})
      .catch(cause=>{if(current)setError(cause.message);});
    return()=>{current=false;};
  },[workspaceId,agentId,project,reload]);

  async function loadMore(kind:'source'|'project'){
    setBusy(true);setError('');
    try{
      if(kind==='source'&&sourceCursor){
        const page=await api.knowledgeSources(workspaceId,sourceCursor);
        setSources(previous=>[...previous,...page.items.filter(source=>source.visibility==='workspace')]);
        setSourceCursor(page.next_cursor);
      }
      if(kind==='project'&&projectCursor){
        const page=await api.projects(workspaceId,projectCursor);
        setProjects(previous=>[...previous,...page.items]);setProjectCursor(page.next_cursor);
      }
    }catch{setError('Could not load more choices.');}
    finally{setBusy(false);}
  }

  async function save(){
    if(!view||busy)return;
    setBusy(true);setError('');setNotice('');
    try{
      show(await api.saveAgentKnowledgePolicy(workspaceId,agentId,project,{
        source_ids:sourceIds,suggest_references:suggest&&sourceIds.length>0,expected_revision:view.revision,
      }));
      setNotice('Knowledge policy saved.');
    }catch(cause){setError(cause instanceof Error?cause.message:'Could not save policy.');}
    finally{setBusy(false);}
  }

  return <div className="organization-form">
    <label>Apply policy to <select value={project} disabled={busy} onChange={event=>{
      setView(null);setError('');setNotice('');setProject(event.target.value);
    }}>
      <option value="">Entire Workspace</option>
      {projects.map(item=><option value={item.id} key={item.id}>{item.name}</option>)}
    </select></label>
    {projectCursor&&<button type="button" disabled={busy} onClick={()=>void loadMore('project')}>Load more projects</button>}
    {error&&<p role="alert">{error}</p>}
    {notice&&<p role="status">{notice}</p>}
    {view&&<>
      <p>{view.policy ? `${view.policy.source_ids.length} approved sources in this policy.` : 'No separate source policy has been saved for this scope.'}
        {project&&' Project access also follows the Workspace policy when one exists.'}</p>
      <label>Add source <select disabled={busy||sourceIds.length>=32} value="" onChange={event=>{
        if(event.target.value)setSourceIds([...sourceIds,event.target.value]);
      }}>
        <option value="">Choose a shared Knowledge source</option>
        {sources.filter(source=>!sourceIds.includes(source.id)).map(source=><option value={source.id} key={source.id}>{source.title}</option>)}
      </select></label>
      {sourceCursor&&<button type="button" disabled={busy} onClick={()=>void loadMore('source')}>Load more sources</button>}
      {sourceIds.length>0 ? <ul>{sourceIds.map(id=><li key={id}>
        <bdi>{sources.find(source=>source.id===id)?.title??id}</bdi>{' '}
        <button type="button" disabled={busy} onClick={()=>setSourceIds(sourceIds.filter(source=>source!==id))}>Remove</button>
      </li>)}</ul> : <p>Saving an empty policy blocks Knowledge references in this scope.</p>}
      <label><input type="checkbox" checked={suggest&&sourceIds.length>0} disabled={busy||!sourceIds.length}
        onChange={event=>setSuggest(event.target.checked)}/> Suggest matching excerpts when preparing replies</label>
      <ActionButton permission="manage" type="button" disabled={busy} onClick={()=>void save()}>Save Knowledge policy</ActionButton>
    </>}
    {error&&<button type="button" disabled={busy} onClick={()=>{setError('');setView(null);setReload(value=>value+1);}}>Reload policy</button>}
  </div>;
}
