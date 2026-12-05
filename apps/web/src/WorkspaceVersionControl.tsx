import { useEffect, useRef, useState } from 'react';
import { api, type ConfigBranch, type ConfigChange, type ConfigChangeDetail, type ConfigCommit, type ConfigDelta, type ConfigEvent, type ConfigPreview, type ResourceRevisionRef, type ConfigPortableManifest, type ConfigImportPreview, type ConfigReleaseSummary, type ConfigRelease, type ConfigChannel } from './api';
import { useAccess } from './Access';
import { readContextVersion } from './pendingReads';
import { UiButton, UiPanel } from './ui/Primitives';
import './ResourceHistory.css';
import NativeEvaluationPanel from './NativeEvaluationPanel';

function requestId() {
  const b=crypto.getRandomValues(new Uint8Array(16)); b[6]=(b[6]&15)|64; b[8]=(b[8]&63)|128;
  const s=Array.from(b,n=>n.toString(16).padStart(2,'0')).join('');
  return [s.slice(0,8),s.slice(8,12),s.slice(12,16),s.slice(16,20),s.slice(20)].join('-');
}
function exactRef(r:ResourceRevisionRef):ResourceRevisionRef {
  return {schema_version:1,workspace_id:r.workspace_id,resource_kind:r.resource_kind,resource_id:r.resource_id,revision_id:r.revision_id,revision_number:r.revision_number,content_sha256:r.content_sha256};
}
function label(r:ResourceRevisionRef|null) { return r ? r.resource_kind+' '+r.resource_id+' v'+r.revision_number+' · '+r.content_sha256.slice(0,12) : 'Absent'; }
function Delta({items}:{items:ConfigDelta[]}) { return <ul className="resource-history-list">{items.map(x=><li key={x.path}><strong>{x.path}</strong><span>{label(x.before)} → {label(x.after)}</span></li>)}</ul>; }
export default function WorkspaceVersionControl({workspaceId,archived}:{workspaceId:string;archived:boolean}) {
  const access=useAccess();
  if(!access) return <p role="status">Confirm workspace access to inspect configuration history.</p>;
  return <Repository key={workspaceId+':'+access.role+':'+access.mode} workspaceId={workspaceId} archived={archived} edit={access.edit} manage={access.manage} review={access.review} local={access.mode==='local'}/>;
}
function Repository({workspaceId,archived,edit,manage,review,local}:{workspaceId:string;archived:boolean;edit:boolean;manage:boolean;review:boolean;local:boolean}) {
  const [branches,setBranches]=useState<ConfigBranch[]>([]), [initialized,setInitialized]=useState(false), [loaded,setLoaded]=useState(false);
  const [name,setName]=useState('main'), [newName,setNewName]=useState(''), [branch,setBranch]=useState<ConfigBranch|null>(null);
  const [events,setEvents]=useState<ConfigEvent[]>([]),[eventBefore,setEventBefore]=useState<number|null>(null),[commit,setCommit]=useState<ConfigCommit|null>(null);
  const [draft,setDraft]=useState<ResourceRevisionRef[]>([]), [message,setMessage]=useState('');
  const [resources,setResources]=useState<{kind:'agent'|'skill';id:string;label:string}[]>([]),[resource,setResource]=useState(''),[versions,setVersions]=useState<ResourceRevisionRef[]>([]),[revision,setRevision]=useState('');
  const [target,setTarget]=useState('main'),[preview,setPreview]=useState<ConfigPreview|null>(null),[reason,setReason]=useState('');
  const [changes,setChanges]=useState<ConfigChange[]>([]),[changeBefore,setChangeBefore]=useState<string|null>(null),[detail,setDetail]=useState<ConfigChangeDetail|null>(null),[note,setNote]=useState('');
  const [extra,setExtra]=useState<ResourceRevisionRef[]>([]),[extraId,setExtraId]=useState('');
  const [portable,setPortable]=useState(''),[importPreview,setImportPreview]=useState<ConfigImportPreview|null>(null);
  const [releases,setReleases]=useState<ConfigReleaseSummary[]>([]),[release,setRelease]=useState<ConfigRelease|null>(null),[tag,setTag]=useState('');
  const [channel,setChannel]=useState<'sandbox'|'staging'>('sandbox'),[selection,setSelection]=useState<ConfigChannel|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
  const sequence=useRef(0), locked=useRef(false);
  const editable=edit&&!archived, reviewable=review&&!archived;
  const alive=(ticket:number,ctx:number)=>ticket===sequence.current&&ctx===readContextVersion();
  function clear(){sequence.current++;locked.current=false;setBusy(false);setBranches([]);setLoaded(false);setInitialized(false);setBranch(null);setEvents([]);setEventBefore(null);setCommit(null);setDraft([]);setResources([]);setResource('');setVersions([]);setRevision('');setPreview(null);setChanges([]);setChangeBefore(null);setDetail(null);setMessage('');setReason('');setNote('');setNewName('');setNotice('');setError('');setExtra([]);setExtraId('');setPortable('');setImportPreview(null);setReleases([]);setRelease(null);setSelection(null);setTag('');}
  async function action(fn:(current:()=>boolean)=>Promise<void>, mutation=false) {
    if(locked.current)return; locked.current=true;const ticket=++sequence.current,ctx=readContextVersion(),current=()=>alive(ticket,ctx);
    setBusy(true);setError('');setNotice('');
    try{await fn(current);}catch(e){if(current())setError((e instanceof Error?e.message:'Request failed')+(mutation?' — Refresh before submitting another change.':''));}
    finally{if(current()){locked.current=false;setBusy(false);}}
  }
  async function refresh(current:()=>boolean, selectName=name){
    const [page,requests]=await Promise.all([api.configBranches(workspaceId),api.configChanges(workspaceId)]);
    if(!current())return;setBranches(page.items);setInitialized(page.initialized);setLoaded(true);setChanges(requests.items);setChangeBefore(requests.next_before);setDetail(null);setPreview(null);
    const chosen=page.items.find(x=>x.name===selectName)??page.items.find(x=>x.name==='main');
    if(!chosen){setBranch(null);setCommit(null);setDraft([]);setEvents([]);return;}
    await readBranch(chosen.name,current);
  }
  async function readBranch(selected:string,current:()=>boolean){
    const page=await api.configHistory(workspaceId,selected);
    const head=page.branch.head_commit_id?await api.configCommitDetail(workspaceId,page.branch.head_commit_id):null;
    if(!current())return;
    if(head&&(head.id!==page.branch.head_commit_id||head.tree.workspace_id!==workspaceId))throw Error('Branch scope changed');
    setName(selected);setBranch(page.branch);setEvents(page.items);setEventBefore(page.next_before);setCommit(head);setDraft(head?.tree.entries.map(x=>exactRef(x.revision))??[]);setMessage('');setPreview(null);setVersions([]);setRevision('');setTarget(selected==='main'?'': 'main');setImportPreview(null);
  }
  useEffect(()=>{clear();void action(c=>refresh(c,'main'));const invalidate=()=>clear();window.addEventListener('agentic_company:permissions-refresh',invalidate);window.addEventListener('agentic_company:session-expired',invalidate);return()=>{sequence.current++;window.removeEventListener('agentic_company:permissions-refresh',invalidate);window.removeEventListener('agentic_company:session-expired',invalidate);};},[workspaceId]);
  function mutate(fn:()=>Promise<unknown>,selected=name){void action(async c=>{await fn();if(c()){await refresh(c,selected);if(c())setNotice('Recorded. No live configuration was activated.');}},true);}
  const chosen=resources.find(x=>x.kind+':'+x.id===resource);
  const ref=versions.find(x=>x.revision_id===revision);
  function binding(d:ConfigChangeDetail){return {request_id:requestId(),expected_version:d.version,expected_preview_sha256:d.preview_sha256,expected_candidate_tree_sha256:d.candidate_tree_sha256};}
  return <UiPanel className="resource-history">
    <h3>Configuration repository</h3><p>Track exact Agent, Skill, Routine and custom Blueprint revisions independently of live grants, bindings and deployments. A merge records history; it does not activate a release.</p>
    <UiButton disabled={busy} onClick={()=>void action(c=>refresh(c))}>Refresh (discard draft)</UiButton>
    {busy&&<p role="status">Working…</p>}{error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
    {loaded&&!initialized&&<>{manage&&!archived?<UiButton variant="primary" disabled={busy} onClick={()=>mutate(()=>api.configInitialize(workspaceId,requestId()),'main')}>Initialize protected main</UiButton>:<p>Repository initialization requires a workspace administrator.</p>}</>}
    {initialized&&<>
      <div className="resource-history-controls"><label>Branch<select value={name} disabled={busy} onChange={e=>{const n=e.target.value;void action(c=>readBranch(n,c));}}>{branches.map(b=><option key={b.name} value={b.name}>{b.name}{b.protected?' (protected)':''}</option>)}</select></label>
      {editable&&branch&&<><label>New branch name<input value={newName} disabled={busy} maxLength={63} onChange={e=>setNewName(e.target.value)}/></label><UiButton disabled={busy||!newName.trim()} onClick={()=>mutate(()=>api.configBranchCreate(workspaceId,{request_id:requestId(),name:newName.trim(),source:branch.name,expected_source_generation:branch.generation,expected_source_head:branch.head_commit_id}),newName.trim())}>Create from selected branch</UiButton></>}</div>
      {branch&&<><p>Generation {branch.generation} · {branch.head_commit_id??'Empty branch'}</p>{commit&&<><p>{commit.message}</p><code>{commit.tree_sha256}</code><p>{commit.tree.dependency_lock.length} exact Skill dependency reference(s)</p></>}
      <h4>Recorded tree / draft</h4><ul className="resource-history-list">{draft.map(r=><li key={r.resource_kind+':'+r.resource_id}>{label(r)}<code>{r.content_sha256}</code>{editable&&!branch.protected&&<UiButton disabled={busy} onClick={()=>setDraft(old=>old.filter(x=>x.resource_kind!==r.resource_kind||x.resource_id!==r.resource_id))}>Remove from draft</UiButton>}</li>)}</ul>
      {editable&&!branch.protected&&<>
        <UiButton disabled={busy} onClick={()=>void action(async c=>{const [agents,skills]=await Promise.all([api.orgAgents(workspaceId),api.skills(workspaceId)]);if(c()){setResources([...agents.map(a=>({kind:'agent' as const,id:a.id,label:a.name})),...skills.map(s=>({kind:'skill' as const,id:s.slug,label:s.slug}))]);setResource('');setVersions([]);setRevision('');}})}>Load available resources</UiButton>
        <div className="resource-history-controls"><label>Resource<select value={resource} disabled={busy} onChange={e=>{setResource(e.target.value);setVersions([]);setRevision('');}}><option value="">Select</option>{resources.map(r=><option key={r.kind+':'+r.id} value={r.kind+':'+r.id}>{r.kind}: {r.label}</option>)}</select></label>
        <UiButton disabled={busy||!chosen} onClick={()=>{if(!chosen)return;void action(async c=>{const p=chosen.kind==='agent'?await api.agentProfileHistory(workspaceId,chosen.id):await api.skillResourceHistory(workspaceId,chosen.id);if(c()){setVersions(p.items.flatMap(r=>'revision_id' in r&&r.workspace_id===workspaceId&&r.resource_id===chosen.id&&r.resource_kind===chosen.kind?[exactRef(r)]:[]));setRevision('');}});}}>Load recent exact revisions</UiButton>
        <label>Revision<select value={revision} disabled={busy} onChange={e=>setRevision(e.target.value)}><option value="">Select</option>{versions.map(r=><option key={r.revision_id} value={r.revision_id}>{label(r)}</option>)}</select></label><UiButton disabled={busy||!ref} onClick={()=>{if(ref)setDraft(old=>[...old.filter(r=>r.resource_kind!==ref.resource_kind||r.resource_id!==ref.resource_id),ref]);}}>Add / replace reference</UiButton></div>
        <UiButton disabled={busy} onClick={()=>void action(async c=>{const p=await api.configExtendedResources(workspaceId);if(c()){setExtra(p.items.filter(r=>r.workspace_id===workspaceId));setExtraId('');if(p.truncated)setNotice('Extended revision list is bounded.');}})}>Load Routine / Blueprint references</UiButton>
        <label>Extended revision<select value={extraId} disabled={busy} onChange={e=>setExtraId(e.target.value)}><option value="">Select</option>{extra.map(r=><option key={r.revision_id} value={r.revision_id}>{label(r)}</option>)}</select></label><UiButton disabled={busy||!extraId} onClick={()=>{const r=extra.find(x=>x.revision_id===extraId);if(r)setDraft(old=>[...old.filter(x=>x.resource_kind!==r.resource_kind||x.resource_id!==r.resource_id),exactRef(r)]);}}>Add / replace extended reference</UiButton>
        <label>Commit message<input maxLength={500} value={message} disabled={busy} onChange={e=>setMessage(e.target.value)}/></label>
        <UiButton variant="primary" disabled={busy||message.trim().length<3||draft.length>64} onClick={()=>mutate(()=>api.configCommit(workspaceId,branch.name,{request_id:requestId(),expected_generation:branch.generation,expected_head:branch.head_commit_id,message,entries:draft}))}>Commit exact tree</UiButton>
      </>}
      <h4>Portable reference manifest</h4><p>Same-workspace exact revision references only; no credentials, artifact bytes or automatic external Git access.</p>
      {commit&&<UiButton disabled={busy} onClick={()=>void action(async c=>{const p=await api.configPortable(workspaceId,commit.id);if(c()){setPortable(JSON.stringify(p.manifest,null,2));setImportPreview(null);}})}>Export reference manifest</UiButton>}
      <label>Manifest JSON<textarea maxLength={262144} rows={6} value={portable} disabled={busy} onChange={e=>{setPortable(e.target.value);setImportPreview(null);}}/></label>
      {editable&&!branch.protected&&<><UiButton disabled={busy||!portable.trim()} onClick={()=>void action(async c=>{const p=await api.configImportPreview(workspaceId,branch.name,JSON.parse(portable) as ConfigPortableManifest);if(c())setImportPreview(p);})}>Preview import</UiButton>{importPreview&&<><Delta items={importPreview.changes}/><UiButton disabled={busy||message.trim().length<3||!importPreview.changes.length||importPreview.protected||importPreview.generation!==branch.generation} onClick={()=>mutate(()=>api.configImport(workspaceId,branch.name,{request_id:requestId(),manifest:JSON.parse(portable) as ConfigPortableManifest,expected_manifest_sha256:importPreview.manifest_sha256,expected_generation:importPreview.generation,expected_head:importPreview.head_commit_id,message}))}>Commit previewed import</UiButton></>}</>}
      <h4>Branch history</h4><ul className="resource-history-list">{events.map(e=><li key={e.id}>#{e.generation} {e.kind} · {e.head_commit_id??'Empty'}</li>)}</ul>
      {eventBefore!==null&&<UiButton disabled={busy} onClick={()=>void action(async c=>{const p=await api.configHistory(workspaceId,name,eventBefore);if(c()){if(p.branch.generation!==branch.generation)throw Error('Branch changed; refresh');setEvents(old=>[...old,...p.items]);setEventBefore(p.next_before);}})}>Older events</UiButton>}
      <div className="resource-history-controls"><label>Merge target<select value={target} disabled={busy} onChange={e=>{setTarget(e.target.value);setPreview(null);}}><option value="">Select</option>{branches.filter(b=>b.name!==name).map(b=><option key={b.name} value={b.name}>{b.name}</option>)}</select></label><UiButton disabled={busy||!target||!branch.head_commit_id} onClick={()=>void action(async c=>{const p=await api.configPreview(workspaceId,name,target);if(c())setPreview(p);})}>Preview merge</UiButton></div>
      {preview&&<><p>Preview {preview.preview_sha256}</p>{preview.blocker&&<p role="alert">{preview.blocker}</p>}{preview.conflicts.map(x=><p key={x.path} role="alert">Conflict {x.path}: {label(x.source)} vs {label(x.target)}</p>)}<Delta items={preview.changes}/>{editable&&preview.candidate_tree&&<><label>Review request reason<textarea value={reason} maxLength={1000} disabled={busy} onChange={e=>setReason(e.target.value)}/></label><UiButton disabled={busy||reason.trim().length<10} onClick={()=>mutate(()=>api.configOpenChange(workspaceId,{request_id:requestId(),source:preview.source.name,target:preview.target.name,expected_preview_sha256:preview.preview_sha256,reason}))}>Open exact change request</UiButton></>}</>}
      </>}
      <h4>Change requests</h4><ul className="resource-history-list">{changes.map(ch=><li key={ch.id}>{ch.source} → {ch.target} · {ch.state}{ch.stale?' · stale':''}<UiButton disabled={busy} onClick={()=>void action(async c=>{const d=await api.configChangeDetail(workspaceId,ch.id);if(c()){setDetail(d);setNote('');}})}>Inspect exact candidate</UiButton></li>)}</ul>
      {changeBefore&&<UiButton disabled={busy} onClick={()=>void action(async c=>{const p=await api.configChanges(workspaceId,changeBefore);if(c()){setChanges(old=>[...old,...p.items]);setChangeBefore(p.next_before);}})}>Older changes</UiButton>}
      {detail&&<><h4>{detail.source} → {detail.target}</h4><p>{detail.reason} · {detail.state}{detail.stale?' · stale':''}</p><code>{detail.candidate_tree_sha256}</code><Delta items={detail.changes}/>{detail.review&&<p>{detail.review.decision} ({detail.review.authority}): {detail.review.note}</p>}
      <NativeEvaluationPanel key={workspaceId+':'+detail.id+':'+detail.version} workspaceId={workspaceId} change={detail} archived={archived} />
      {reviewable&&!detail.stale&&detail.state==='open'&&<><p>{local?'Local confirmation is not independent human review.':'The server requires an independent reviewer.'}</p><label>Review note<textarea maxLength={1000} value={note} disabled={busy} onChange={e=>setNote(e.target.value)}/></label>{(['accepted','changes_required'] as const).map(decision=><UiButton key={decision} disabled={busy||note.trim().length<10} onClick={()=>mutate(()=>api.configReview(workspaceId,detail.id,{...binding(detail),decision,note}))}>{decision==='accepted'?'Approve exact candidate':'Request changes'}</UiButton>)}</>}
      {reviewable&&!detail.stale&&detail.state==='approved'&&<UiButton disabled={busy} onClick={()=>mutate(()=>api.configMerge(workspaceId,detail.id,{...binding(detail),confirm:true}))}>Merge reviewed configuration (no activation)</UiButton>}</>}
      <h4>Reviewed releases</h4><p>Release artifacts and channel selections are validation candidates, not deployments or runtime activation.</p>
      {reviewable&&detail?.state==='merged'&&detail.target==='main'&&commit&&branch?.name==='main'&&detail.merge_commit_id===commit.id&&<><label>Release tag<input value={tag} maxLength={80} disabled={busy} onChange={e=>setTag(e.target.value)}/></label><UiButton disabled={busy||!tag.trim()} onClick={()=>void action(async c=>{const p=await api.configPublish(workspaceId,{request_id:requestId(),tag:tag.trim(),change_id:detail.id,commit_id:commit.id,expected_commit_sha256:commit.commit_sha256});if(c()){setRelease(p);setSelection(null);setNotice('Release candidate recorded. No deployment.');}},true)}>Publish exact reviewed release</UiButton></>}
      <UiButton disabled={busy} onClick={()=>void action(async c=>{const p=await api.configReleases(workspaceId);if(c()){setReleases(p.items);if(p.truncated)setNotice('Release list is bounded.');}})}>Load releases</UiButton>
      <ul className="resource-history-list">{releases.map(r=><li key={r.id}>{r.tag} · {r.manifest_sha256.slice(0,12)}<UiButton disabled={busy} onClick={()=>void action(async c=>{const p=await api.configRelease(workspaceId,r.id);if(c()){setRelease(p);setSelection(null);}})}>Inspect release</UiButton></li>)}</ul>
      {release&&<><p>{release.tag} · {release.manifest.review_authority} · {release.manifest.purpose}</p><code>{release.manifest_sha256}</code><p>{release.manifest.tree.entries.length} exact resource reference(s)</p><label>Validation channel<select value={channel} disabled={busy} onChange={e=>{setChannel(e.target.value as 'sandbox'|'staging');setSelection(null);}}><option value="sandbox">Sandbox</option><option value="staging">Staging</option></select></label><UiButton disabled={busy} onClick={()=>void action(async c=>{const p=await api.configChannel(workspaceId,channel);if(c())setSelection(p);})}>Read current selection</UiButton>{selection&&<><p>Generation {selection.generation} · {selection.release_id??'No selection'}</p>{manage&&!archived&&<UiButton disabled={busy||selection.release_id===release.id} onClick={()=>void action(async c=>{const p=await api.configSelectChannel(workspaceId,channel,{request_id:requestId(),release_id:release.id,manifest_sha256:release.manifest_sha256,expected_generation:selection.generation});if(c()){setSelection(p);setNotice('Validation selection recorded. No runtime change.');}},true)}>Select / restore candidate (no runtime activation)</UiButton>}</>}</>}
    </>}
  </UiPanel>;
}
