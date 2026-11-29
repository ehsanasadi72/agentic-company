import type {OperatingModel} from './api';
import {readOverviewQuery,type OverviewLens} from './overviewQuery.ts';

export function resolveOverviewLens(search:string,stored:string|null,model:OperatingModel,blueprintId:string,hasLoadedWork:boolean):OverviewLens{
  if(new URLSearchParams(search).has('lens'))return readOverviewQuery(search).lens;
  if(stored==='structure'||stored==='work'||stored==='collaboration')return stored;
  if(model==='project'||model==='mission'||blueprintId==='research-lab')return 'work';
  if(model==='company'&&hasLoadedWork)return 'work';
  return 'structure';
}
