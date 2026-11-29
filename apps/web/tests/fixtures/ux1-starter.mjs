// Synthetic UX1 browser and projection fixtures. Never imported by application code.
export function fixtureWorkspaces(count){
  return Array.from({length:count},(_,index)=>({
    id:`00000000-0000-4000-8000-${String(index+1).padStart(12,'0')}`,
    name:`Fixture Workspace ${String(index+1).padStart(3,'0')}`,
    description:'Synthetic UX1 fixture',blueprint_id:'autonomous-company',created_at:'2026-01-01T00:00:00Z',
  }));
}

export const fixtureOrganization={
  workspaceId:'00000000-0000-4000-8000-000000000001',
  agents:[
    {id:'a',workspace_id:'00000000-0000-4000-8000-000000000001',name:'Fixture Agent A',role:'Planner',enabled:true,capabilities:[],skills:[],model_profile:null,version:1},
    {id:'b',workspace_id:'00000000-0000-4000-8000-000000000001',name:'Fixture Agent B',role:'Reviewer',enabled:false,capabilities:[],skills:[],model_profile:null,version:1},
  ],
  teams:[{id:'t',workspace_id:'00000000-0000-4000-8000-000000000001',name:'Fixture Team',member_ids:['a','b']}],
  relations:[{id:'r',source_id:'a',target_id:'b',kind:'consults'}],
};
