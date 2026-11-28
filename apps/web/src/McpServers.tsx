import {useEffect,useRef,useState} from 'react';
import {api,type McpServer} from './api';
import {useAccess} from './Access';
import './WorkspaceAdministration.css';

export default function McpServers({workspaceId}:{workspaceId:string}) {
  const access=useAccess();
  const [open,setOpen]=useState(false);
  if(!access?.manage)return null;
  return <details className="settings-disclosure" onToggle={event=>setOpen(event.currentTarget.open)}>
    <summary>MCP servers</summary>
    {open&&<Registry workspaceId={workspaceId}/>}
  </details>;
}

function Registry({workspaceId}:{workspaceId:string}) {
  const [servers,setServers]=useState<McpServer[]|null>(null);
  const [name,setName]=useState('');
  const [endpoint,setEndpoint]=useState('');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const ticket=useRef(0);
  async function load(){
    const id=++ticket.current;
    setError('');
    try{const rows=await api.mcpServers(workspaceId);if(id===ticket.current)setServers(rows);}
    catch(cause){if(id===ticket.current)setError(cause instanceof Error?cause.message:'MCP servers could not be loaded.');}
  }
  useEffect(()=>{void load();return()=>{ticket.current+=1;};},[workspaceId]);
  async function change(submit:()=>Promise<McpServer>,created=false){
    if(busy)return;
    setBusy(true);setError('');
    const id=ticket.current;
    try{
      const server=await submit();
      if(ticket.current!==id)return;
      if(created){setName('');setEndpoint('');}
      setServers(current=>[...(current??[]).filter(row=>row.id!==server.id),server].sort((a,b)=>a.name.localeCompare(b.name)));
    }catch(cause){if(ticket.current===id)setError(cause instanceof Error?cause.message:'MCP request failed.');}
    finally{setBusy(false);}
  }
  return <div className="workspace-administration">
    <div className="workspace-admin-toolbar"><button type="button" disabled={busy} onClick={()=>void load()}>Refresh</button></div>
    <p className="quiet">Register an operator-approved HTTPS endpoint and inspect its tool catalog before granting access. This preview supports stateless JSON discovery.</p>
    {error&&<p role="alert">{error}</p>}
    <form className="workspace-member-form" onSubmit={event=>{
      event.preventDefault();if(name.trim()&&endpoint.trim())void change(()=>api.addMcpServer(workspaceId,name.trim(),endpoint.trim()),true);
    }}>
      <label>MCP endpoint <input type="url" value={endpoint} required maxLength={500} onChange={event=>setEndpoint(event.target.value)}/></label>
      <label>Server name <input value={name} required minLength={2} maxLength={120} onChange={event=>setName(event.target.value)}/></label>
      <button type="submit" disabled={busy||servers===null}>Register server</button>
    </form>
    {servers===null&&!error&&<p role="status">Loading MCP servers…</p>}
    {servers?.length===0&&<p>No registered MCP servers.</p>}
    {!!servers?.length&&<ul className="workspace-audit-list">{servers.map(server=><li key={server.id}>
      <strong dir="auto">{server.name}</strong><small>{server.endpoint}</small>
      <p>{server.approved?(server.enabled?'Enabled':'Disabled'):'Endpoint approval required'}</p>
      <div className="workspace-member-actions">
        <button type="button" disabled={busy||!server.enabled||!server.approved} onClick={()=>void change(()=>api.discoverMcpTools(workspaceId,server))}>Discover tools</button>
        <button type="button" disabled={busy||(!server.enabled&&!server.approved)} onClick={()=>void change(()=>api.setMcpState(workspaceId,server))}>{server.enabled?'Disable server':'Enable server'}</button>
      </div>
      {server.catalog_sha256&&<details><summary>Saved catalog ({server.tools.length} tools)</summary>
        <small>SHA-256 <code>{server.catalog_sha256}</code></small>
        <ul>{server.tools.map(tool=><li key={tool.name}><strong>{tool.name}</strong><p dir="auto">{tool.description}</p><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(tool.input_schema,null,2)}</pre></li>)}</ul>
      </details>}
    </li>)}</ul>}
  </div>;
}
