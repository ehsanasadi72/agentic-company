const ID=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const ENTITY=/^(agent|mission|task|project):([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i;
export type OverviewLens='structure'|'collaboration'|'work';

export function readOverviewQuery(search:string):{lens:OverviewLens;entityId:string|null}{
  const query=new URLSearchParams(search);
  const lens=query.get('lens');
  const entity=query.get('entity');
  const nextLens=lens==='collaboration'||lens==='work'?lens:'structure';
  const match=entity?.match(ENTITY);
  return {lens:nextLens,entityId:match&&(nextLens==='work'?match[1]!=='agent':match[1]==='agent')?entity:null};
}

export function overviewSearch(lens:OverviewLens,entityId:string|null):string{
  const query=new URLSearchParams();
  query.set('lens',lens);
  const match=entityId?.match(ENTITY);
  if(match&&(lens==='work'?match[1]!=='agent':match[1]==='agent')&&ID.test(match[2]))query.set('entity',entityId!);
  return `?${query.toString()}`;
}
