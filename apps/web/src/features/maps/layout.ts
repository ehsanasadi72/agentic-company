import dagre from '@dagrejs/dagre';
import type {MapProjection} from './types';

export function layoutMap(projection:MapProjection,direction:'TB'|'LR'){
  const nodes=[...projection.nodes].sort((a,b)=>a.id.localeCompare(b.id));
  const ids=new Set(nodes.map(node=>node.id));
  const edges=projection.edges.filter(edge=>ids.has(edge.source)&&ids.has(edge.target)).sort((a,b)=>a.id.localeCompare(b.id));
  const graph=new dagre.graphlib.Graph({multigraph:true});
  graph.setGraph({rankdir:direction,nodesep:38,ranksep:72,marginx:24,marginy:24});graph.setDefaultEdgeLabel(()=>({}));
  nodes.forEach(node=>graph.setNode(node.id,{width:184,height:64}));
  edges.forEach(edge=>graph.setEdge(edge.source,edge.target,{},edge.id));
  dagre.layout(graph);
  return {nodes:nodes.map(node=>{const point=graph.node(node.id);return {...node,x:point.x-92,y:point.y-32};}),edges};
}
