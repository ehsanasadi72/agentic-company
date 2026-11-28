import type { WorkspaceTab } from './routes';
import type { IconName } from './ui/Icon';

type Area = 'overview' | 'assistant' | 'tasks' | 'projects' | 'team' | 'knowledge' | 'settings';

export const workspaceSections: {tab: WorkspaceTab; label: string; area: Area; icon: IconName}[] = [
  {tab:'overview',label:'Overview',area:'overview',icon:'overview'},
  {tab:'assistant',label:'Assistant',area:'assistant',icon:'agent'},
  {tab:'conversations',label:'Agent Chat',area:'assistant',icon:'chat'},
  {tab:'tasks',label:'Tasks',area:'tasks',icon:'tasks'},
  {tab:'reviews',label:'Decisions',area:'tasks',icon:'review'},
  {tab:'projects',label:'Projects',area:'projects',icon:'project'},
  {tab:'goals',label:'Goals',area:'projects',icon:'goal'},
  {tab:'missions',label:'Missions',area:'tasks',icon:'mission'},
  {tab:'team',label:'Team',area:'team',icon:'team'},
  {tab:'knowledge',label:'Knowledge',area:'knowledge',icon:'knowledge'},
  {tab:'settings',label:'Settings',area:'settings',icon:'settings'},
];

export const workspaceAreas = workspaceSections.filter(section => section.area === section.tab)
  .map(section => section.tab === 'tasks' ? {...section,label:'Work'} : section);

export const overviewSections = [
  {id: 'main-content', label: 'Summary'},
  {id: 'workspace-architecture', label: 'Architecture'},
  {id: 'workspace-activity', label: 'Recent work'},
] as const;
