import type { WorkspaceTab } from './routes';
import type { IconName } from './ui/Icon';

type Area = 'overview' | 'assistant' | 'tasks' | 'reviews' | 'team' | 'knowledge' | 'settings';

export const workspaceSections: {tab: WorkspaceTab; label: string; area: Area; icon: IconName}[] = [
  {tab:'overview',label:'Home',area:'overview',icon:'overview'},
  {tab:'assistant',label:'Assistant',area:'assistant',icon:'agent'},
  {tab:'conversations',label:'Agent Chat',area:'assistant',icon:'chat'},
  {tab:'tasks',label:'Tasks',area:'tasks',icon:'tasks'},
  {tab:'projects',label:'Projects',area:'tasks',icon:'project'},
  {tab:'missions',label:'Missions',area:'tasks',icon:'mission'},
  {tab:'goals',label:'Goals',area:'tasks',icon:'goal'},
  {tab:'reviews',label:'Decisions',area:'reviews',icon:'review'},
  {tab:'team',label:'Team',area:'team',icon:'team'},
  {tab:'knowledge',label:'Knowledge',area:'knowledge',icon:'knowledge'},
  {tab:'settings',label:'Settings',area:'settings',icon:'settings'},
];

const areaLabels: Partial<Record<Area, string>> = {tasks: 'Work', reviews: 'Inbox'};

export const workspaceAreas = workspaceSections
  .filter(section => section.area === section.tab)
  .map(section => ({...section, label: areaLabels[section.area] ?? section.label}));

export const overviewSections = [
  {id: 'main-content', label: 'Summary'},
  {id: 'workspace-architecture', label: 'Architecture'},
  {id: 'workspace-activity', label: 'Recent work'},
] as const;
