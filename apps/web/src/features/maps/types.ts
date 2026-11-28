export type MapNode = {id:string;workspaceId:string;kind:'team'|'agent'|'project'|'mission'|'task';label:string;detail:string;enabled?:boolean};
export type MapEdge = {id:string;source:string;target:string;kind:'membership'|'project_membership'|'reports_to'|'consults'|'delegates_to'|'escalates_to'|'reviews_for'|'peers'|'prerequisite'|'mission_task';label:string;
  provenance:'configured'|'recorded';referenceId:string};
export type MapProjection = {nodes:MapNode[];edges:MapEdge[];omittedReferences:number};
