import type {ComponentProps} from 'react';
import {Activity,BookOpen,Bot,Building2,Check,ChevronDown,ChevronRight,Folder,House,ListChecks,Menu,MessageSquare,PanelLeft,Pin,Plus,RefreshCw,Route,Search,Settings,Target,Users,X} from 'lucide-react';
import type {OperatingModel} from '../api';

const icons = {activity:Activity,knowledge:BookOpen,agent:Bot,company:Building2,review:Check,
  chevronDown:ChevronDown,chevronRight:ChevronRight,project:Folder,overview:House,tasks:ListChecks,
  menu:Menu,chat:MessageSquare,add:Plus,refresh:RefreshCw,mission:Route,search:Search,settings:Settings,
  goal:Target,team:Users,pin:Pin,close:X,panel:PanelLeft} as const;
export type IconName = keyof typeof icons;
export const iconNames=Object.keys(icons) as IconName[];
export function Icon({name,...props}:{name:IconName}&Omit<ComponentProps<typeof House>,'ref'>){
  const Component=icons[name];
  return <Component size={18} strokeWidth={1.8} aria-hidden="true" {...props}/>;
}
export const operatingModelIcon:Record<OperatingModel,IconName>={
  company:'company',team:'team',project:'project',mission:'mission',custom:'overview',
};
