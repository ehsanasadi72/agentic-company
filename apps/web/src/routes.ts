export type WorkspaceTab = 'overview' | 'assistant' | 'conversations' | 'knowledge' | 'missions' | 'tasks' | 'projects' | 'goals' | 'team' | 'settings' | 'reviews';
export type Route = { screen: 'home' | 'create' | 'not-found' } |
  { screen: 'workspace'; workspaceId: string; tab: WorkspaceTab; missionId?: string; taskId?: string; projectId?: string; goalId?: string; agentId?: string; agentView?: 'configuration'; sourceId?: string; sourceRevision?: number; conversationId?: string; improvementId?: string; inboxView?: 'attention'; newTask?: boolean; newConversation?: boolean; newConversationAgentId?: string; taskAssistant?: boolean };
const ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function parseRoute(pathname: string): Route {
  const path = pathname.replace(/\/+$/, '') || '/';
  if (path === '/') return { screen: 'home' };
  if (path === '/workspaces/new') return { screen: 'create' };
  const parts = path.split('/').slice(1);
  if (parts[0] !== 'workspaces' || !ID.test(parts[1] ?? '')) return { screen: 'not-found' };
  const tab = parts[2] ?? 'overview';
  if (tab === 'assistant') {
    if (parts.length === 3) return {screen:'workspace',workspaceId:parts[1],tab,newConversation:true};
    if (parts.length === 4 && ID.test(parts[3])) return {screen:'workspace',workspaceId:parts[1],tab,conversationId:parts[3]};
    return {screen:'not-found'};
  }
  if (!['overview', 'conversations', 'knowledge', 'missions', 'tasks', 'projects', 'goals', 'team', 'settings', 'reviews'].includes(tab)) return { screen: 'not-found' };
  if (tab === 'conversations' && parts[3] === 'assistant') {
    if (parts.length === 4) return {screen:'workspace',workspaceId:parts[1],tab,taskAssistant:true,newConversation:true};
    if (parts.length === 5 && ID.test(parts[4])) return {screen:'workspace',workspaceId:parts[1],tab,taskAssistant:true,conversationId:parts[4]};
    return {screen:'not-found'};
  }
  if (tab === 'conversations' && parts.length === 5 && parts[3] === 'new' && ID.test(parts[4])) return {screen:'workspace',workspaceId:parts[1],tab:'conversations',newConversationAgentId:parts[4]};
  if (tab === 'conversations' && parts.length === 4 && parts[3] === 'new') return {screen:'workspace',workspaceId:parts[1],tab:'conversations',newConversation:true};
  if (tab === 'conversations' && parts.length === 4 && ID.test(parts[3])) return {screen:'workspace',workspaceId:parts[1],tab:'conversations',conversationId:parts[3]};
  if (tab === 'tasks' && parts.length === 4 && parts[3] === 'new') return {screen:'workspace', workspaceId:parts[1], tab:'tasks', newTask:true};
  if (tab === 'tasks' && parts.length === 4 && ID.test(parts[3])) return {screen:'workspace', workspaceId:parts[1], tab:'tasks', taskId:parts[3]};
  if (tab === 'projects' && parts.length === 4 && ID.test(parts[3])) return {screen:'workspace',workspaceId:parts[1],tab:'projects',projectId:parts[3]};
  if (tab === 'goals' && parts.length === 4 && ID.test(parts[3])) return {screen:'workspace',workspaceId:parts[1],tab:'goals',goalId:parts[3]};
  if (tab === 'knowledge' && ID.test(parts[3] ?? '')) {
    if (parts.length === 4) return {screen:'workspace',workspaceId:parts[1],tab,sourceId:parts[3]};
    if (parts.length === 5 && /^[1-9][0-9]{0,8}$/.test(parts[4])) {
      return {screen:'workspace',workspaceId:parts[1],tab,sourceId:parts[3],sourceRevision:Number(parts[4])};
    }
  }
  if (tab === 'team' && parts.length === 6 && parts[3] === 'agents' && ID.test(parts[4]) && parts[5] === 'configuration') {
    return {screen:'workspace',workspaceId:parts[1],tab,agentId:parts[4],agentView:'configuration'};
  }
  if (tab === 'team' && parts.length === 5 && parts[3] === 'agents' && ID.test(parts[4])) return {screen:'workspace',workspaceId:parts[1],tab:'team',agentId:parts[4]};
  if (tab === 'reviews' && parts.length === 5 && parts[3] === 'improvements' && ID.test(parts[4]))
    return {screen: 'workspace', workspaceId: parts[1], tab, improvementId: parts[4]};
  if (tab === 'reviews' && parts.length === 4 && parts[3] === 'attention')
    return {screen: 'workspace', workspaceId: parts[1], tab, inboxView: 'attention'};
  if (parts.length > 6 || (parts.length >= 4 && (tab !== 'missions' ||
      (parts[3] !== 'new' && !ID.test(parts[3]))))) return { screen: 'not-found' };
  if (parts.length > 4 && (parts.length !== 6 || parts[4] !== 'tasks' ||
      !ID.test(parts[3]) || !ID.test(parts[5]))) return { screen: 'not-found' };
  if (parts.length === 6) return { screen: 'workspace', workspaceId: parts[1], tab: 'missions', missionId: parts[3], taskId: parts[5] };
  return { screen: 'workspace', workspaceId: parts[1], tab: tab as WorkspaceTab, missionId: parts[3] };
}

export function workspacePath(id: string, tab: WorkspaceTab = 'overview', missionId?: string): string {
  return `/workspaces/${encodeURIComponent(id)}/${tab}${missionId ? '/' + encodeURIComponent(missionId) : ''}`;
}

export function taskPath(workspaceId: string, missionId: string, taskId: string): string {
  return workspacePath(workspaceId, 'missions', missionId) + '/tasks/' + encodeURIComponent(taskId);
}

export function skillImprovementPath(workspaceId: string, improvementId: string): string {
  return workspacePath(workspaceId, 'reviews') + '/improvements/' + encodeURIComponent(improvementId);
}

export function inboxAttentionPath(workspaceId: string): string {
  return workspacePath(workspaceId, 'reviews') + '/attention';
}

export function manualTaskPath(workspaceId: string, taskId: string): string {
  return workspacePath(workspaceId, 'tasks') + '/' + encodeURIComponent(taskId);
}

export function newManualTaskPath(workspaceId: string): string {
  return workspacePath(workspaceId, 'tasks') + '/new';
}

export function newAgentConversationPath(workspaceId: string, agentId: string): string {
  return newConversationPath(workspaceId) + '/' + encodeURIComponent(agentId);
}

export function newConversationPath(workspaceId: string): string {
  return workspacePath(workspaceId, 'conversations') + '/new';
}

export function conversationPath(workspaceId:string,conversationId:string):string{
  return workspacePath(workspaceId,'conversations')+'/'+encodeURIComponent(conversationId);
}

export function taskAssistantPath(workspaceId:string,conversationId?:string):string {
  const base = workspacePath(workspaceId,'conversations') + '/assistant';
  return conversationId ? base + '/' + encodeURIComponent(conversationId) : base;
}

export function workspaceAssistantPath(workspaceId:string,conversationId?:string):string {
  return workspacePath(workspaceId,'assistant',conversationId);
}

export function projectPath(workspaceId:string,projectId:string):string {
  return workspacePath(workspaceId,'projects')+'/'+encodeURIComponent(projectId);
}

export function goalPath(workspaceId:string,goalId:string):string {
  return workspacePath(workspaceId,'goals')+'/'+encodeURIComponent(goalId);
}

export function agentPath(workspaceId:string,agentId:string):string {
  return workspacePath(workspaceId,'team')+'/agents/'+encodeURIComponent(agentId);
}

export function knowledgeSourcePath(workspaceId: string, sourceId: string, revision?: number): string {
  return workspacePath(workspaceId, 'knowledge', sourceId) + (revision ? '/' + revision : '');
}

export function agentConfigurationPath(workspaceId: string, agentId: string): string {
  return agentPath(workspaceId, agentId) + '/configuration';
}
