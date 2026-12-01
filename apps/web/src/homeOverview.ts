import type {Mission, OrgAgent, OverviewResources, ReviewInbox, WorkInboxItem, WorkInboxSummary} from './api';
import {missionStatus} from './missionStatus';
import {manualTaskPath, projectPath, taskPath, workspacePath} from './routes';
import {workItemStatus} from './workBoard';

export type HomeSourceState = 'loading' | 'ready' | 'error' | 'forbidden' | 'stale';
export type HomeSource<T> = {workspaceId: string; context: string; state: HomeSourceState; value: T | null};
export type HomeTaskPage = {items: WorkInboxItem[]; next_cursor: string | null; summary?: WorkInboxSummary};
export type HomeParticipant = {id: string; name: string};
export type HomeFocusCard = {
  id: string; kind: 'mission' | 'project' | 'task'; path: string; title: string;
  description: string; status: string; tone: 'neutral' | 'warning' | 'info';
  outcomeLabel: string; outcome: string; taskLabel: string; participants: HomeParticipant[];
};
export type HomeOverviewInput = {
  reviews: HomeSource<ReviewInbox>; tasks: HomeSource<HomeTaskPage>;
  resources: HomeSource<OverviewResources>; agents: HomeSource<OrgAgent[]>;
  missions: HomeSource<Mission[]>; context: string; canRead: boolean; canReview: boolean; archived: boolean;
};

// Inbox records do not carry a workspace id. Their response envelope must retain
// the request scope; an old workspace's last successful response is never a fallback.
export function homeSourceState(workspaceId: string, source: Pick<HomeSource<unknown>, 'workspaceId' | 'context' | 'state'>, context = source.context): HomeSourceState {
  if (source.workspaceId !== workspaceId) return 'loading';
  return source.context === context ? source.state : 'stale';
}
export function currentHomeSource<T>(workspaceId: string, source: HomeSource<T>, context = source.context): T | null {
  return homeSourceState(workspaceId, source, context) === 'ready' ? source.value : null;
}
export function homeTaskPath(workspaceId: string, task: WorkInboxItem): string {
  return task.kind === 'mission' && task.mission_id
    ? taskPath(workspaceId, task.mission_id, task.id) : manualTaskPath(workspaceId, task.id);
}
function taskRank(task: WorkInboxItem): number {
  const column = workItemStatus(task).column;
  return ({attention: 0, review: 1, progress: 2, todo: 3, outcomes: 4})[column];
}
function participants(tasks: WorkInboxItem[], agents: OrgAgent[]): HomeParticipant[] {
  const people = new Map<string, HomeParticipant>();
  for (const task of tasks) {
    if (task.owner_type === 'human' && task.owner_is_current_user)
      people.set('current-user', {id: 'current-user', name: 'You'});
    if (task.owner_type === 'agent') {
      const agent = agents.find(item => item.id === task.owner_agent_id);
      if (agent) people.set(agent.id, {id: agent.id, name: agent.name});
    }
  }
  return [...people.values()];
}
const countTasks = (count: number) => `${count} loaded ${count === 1 ? 'task' : 'tasks'}`;

export function projectHomeOverview(workspaceId: string, input: HomeOverviewInput) {
  const read = <T>(source: HomeSource<T>) => input.canRead ? currentHomeSource(workspaceId, source, input.context) : null;
  const sourceState = (source: HomeSource<unknown>) => input.canRead ? homeSourceState(workspaceId, source, input.context) : 'loading';
  const taskPage = read(input.tasks);
  const tasks = taskPage?.items ?? [];
  const resources = read(input.resources);
  const agents = (read(input.agents) ?? [])
    .filter(agent => agent.workspace_id === workspaceId);
  const missions = (read(input.missions) ?? [])
    .filter(mission => mission.workspace_id === workspaceId);
  const projects = (resources?.work_projects ?? [])
    .filter(project => project.workspace_id === workspaceId && project.status === 'active');
  const reviews = input.canReview ? read(input.reviews) : null;
  const reviewCount = reviews?.total ?? null;
  const personalTasks = tasks.filter(task => task.owner_type === 'human' && task.owner_is_current_user
    && workItemStatus(task).column !== 'outcomes').sort((a, b) => taskRank(a) - taskRank(b));
  const taskLabel = (linked: WorkInboxItem[]) => taskPage ? countTasks(linked.length)
    : sourceState(input.tasks) === 'loading' ? 'Loading tasks…' : 'Task details unavailable';
  const cards: HomeFocusCard[] = [];
  const includedMissions = new Set<string>();
  const missionRank = (mission: Mission) => ({attention: 0, active: 1, neutral: 2})[missionStatus(mission).tone] ?? 2;
  for (const mission of [...missions].sort((a, b) => missionRank(a) - missionRank(b)).slice(0, 2)) {
    const status = missionStatus(mission);
    const linked = tasks.filter(task => task.kind === 'mission' && task.mission_id === mission.id);
    const project = projects.find(item => item.mission_ids.includes(mission.id));
    includedMissions.add(mission.id);
    cards.push({id: mission.id, kind: 'mission', path: workspacePath(workspaceId, 'missions', mission.id),
      title: mission.objective, description: project?.name ?? 'Mission', status: status.label,
      tone: status.tone === 'attention' ? 'warning' : status.tone === 'active' ? 'info' : 'neutral',
      outcomeLabel: mission.proposal?.summary ? 'Current plan' : 'Next step',
      outcome: mission.proposal?.summary || status.next, taskLabel: taskLabel(linked), participants: participants(linked, agents)});
  }
  for (const project of projects) {
    if (cards.length === 2) break;
    if (project.mission_ids.some(id => includedMissions.has(id))) continue;
    const linked = tasks.filter(task => project.task_ids.includes(task.id)
      || !!task.mission_id && project.mission_ids.includes(task.mission_id));
    const next = [...linked].sort((a, b) => taskRank(a) - taskRank(b))[0];
    cards.push({id: project.id, kind: 'project', path: projectPath(workspaceId, project.id), title: project.name,
      description: next?.title ?? 'Open the project to inspect its linked work.', status: 'Active project', tone: 'neutral',
      outcomeLabel: next?.expected_result ? 'Expected result' : next ? 'Task status' : 'Next step',
      outcome: next?.expected_result || (next ? workItemStatus(next).label : 'Add work to this project when you are ready.'),
      taskLabel: taskLabel(linked), participants: participants(linked, agents)});
  }
  // A standalone workspace still has useful real work before it has a Mission or Project.
  if (!cards.length) for (const task of [...tasks].sort((a, b) => taskRank(a) - taskRank(b)).slice(0, 2)) {
    const status = workItemStatus(task);
    cards.push({id: task.id, kind: 'task', path: homeTaskPath(workspaceId, task), title: task.title,
      description: task.projects?.map(project => project.name).join(' · ') || 'Task',
      status: status.label + (status.qaLabel ? ` · ${status.qaLabel}` : ''),
      tone: status.column === 'attention' || status.column === 'review' ? 'warning' : status.column === 'progress' ? 'info' : 'neutral',
      outcomeLabel: task.expected_result ? 'Expected result' : 'Next step',
      outcome: task.expected_result || 'Open the task to inspect its recorded work.',
      taskLabel: 'Task details', participants: participants([task], agents)});
  }
  let subtitle = 'Pick up your work or bring a new outcome to the Assistant.';
  if (!input.canRead) subtitle = 'Checking workspace access before showing recorded work.';
  else if (input.archived) subtitle = 'This workspace is archived. You can still explore its recorded work.';
  else if (reviewCount !== null && reviewCount > 0)
    subtitle = `${reviewCount} ${reviewCount === 1 ? 'decision is' : 'decisions are'} waiting for your review. Your next step is right here.`;
  else if (reviewCount === 0) subtitle = 'No decisions are waiting in your review queue. Pick up your work or start something new.';
  else if (input.canReview && ['error', 'stale'].includes(sourceState(input.reviews)))
    subtitle = 'Your review queue could not be confirmed. You can still explore the work below.';
  return {subtitle, reviewCount, cards, personalTasks: personalTasks.slice(0, 4), personalTaskCount: personalTasks.length,
    taskPagePartial: !!taskPage?.next_cursor, projectPreviewPartial: !!resources?.project_preview_truncated,
    agents, missions, tasks: taskPage?.items ?? null, resources, workSummary: taskPage?.summary ?? null};
}
