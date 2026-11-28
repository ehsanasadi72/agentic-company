import type {KnowledgeHit} from './api';

export default function SuggestedKnowledge({sources,enabled,onChange}:{
  sources:KnowledgeHit[];enabled:boolean;onChange:(enabled:boolean)=>void;
}){
  if(!sources.length)return null;
  return <div className="conversation-task-draft">
    <label><input type="checkbox" checked={enabled} onChange={event=>onChange(event.target.checked)}/>
      Include {sources.length} matching Knowledge {sources.length===1?'excerpt':'excerpts'}
    </label>
    <details><summary>Review suggested excerpts</summary>
      <ul>{sources.map(source=><li key={source.source_id}>
        <bdi>{source.source_title}</bdi> · revision {source.revision}<p dir="auto">{source.quote}</p>
      </li>)}</ul>
    </details>
  </div>;
}
