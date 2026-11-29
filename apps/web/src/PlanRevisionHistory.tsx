import {useEffect,useState} from 'react';
import {api,type PlanRevision} from './api';
import {lineDiff} from './lineDiff';

function planText(plan:NonNullable<PlanRevision['result']>){return [
  'Summary: '+plan.summary,
  ...plan.steps.map((step,index)=>`Step ${index+1}: ${step}`),
  ...plan.acceptance_criteria.map((item,index)=>`Accept ${index+1}: ${item}`),
  ...plan.open_questions.map((item,index)=>`Question ${index+1}: ${item}`),
  ...(plan.tasks??[]).map(task=>`Task ${task.key}: ${task.title} | ${task.deliverable} | capabilities=${task.required_capabilities.join(',')} | after=${task.depends_on.join(',')}`),
].join('\n');}

export default function PlanRevisionHistory({workspaceId,missionId,planState}:{workspaceId:string;missionId:string;planState:string}){
  const [items,setItems]=useState<PlanRevision[]>([]),[error,setError]=useState('');
  const [selectedNumber,setSelectedNumber]=useState<number|null>(null);
  useEffect(()=>{let active=true;void api.planRevisions(workspaceId,missionId)
    .then(data=>{if(active){setItems(data.items);setSelectedNumber(current=>data.items.some(item=>item.number===current)?current:data.items.at(-1)?.number??null);setError('');}})
    .catch(()=>{if(active)setError('Plan revision history could not be loaded.');});
    return()=>{active=false;};},[workspaceId,missionId,planState]);
  if(error)return <p role="alert">{error}</p>;
  if(!items.length)return null;
  const selected=items.find(item=>item.number===selectedNumber)??items.at(-1)!;
  return <details className="technical-details"><summary>Plan revision history ({items.length})</summary>
    <label>Inspect revision <select value={selected.number} onChange={event=>setSelectedNumber(Number(event.target.value))}>
      {items.map(item=><option key={item.number} value={item.number}>Revision {item.number} · {item.state}</option>)}
    </select></label>
    {[selected].map(item=><section key={item.number} aria-label={'Plan revision '+item.number}>
      <h4>Revision {item.number} · {item.state}</h4>
      <p>Previous plan: {item.source.summary}</p>
      <ol>{item.answers.map(answer=><li key={answer.index}>{answer.question} → {answer.answer} (v{answer.answer_version})</li>)}</ol>
      {item.result?<><p>Revised plan: {item.result.summary}</p>
        <div className="code-diff-scroll" role="region" aria-label={'Plan revision '+item.number+' changes'} tabIndex={0}>
          <table className="code-diff"><tbody>{lineDiff(planText(item.source),planText(item.result)).lines.map((line,index)=><tr key={index} className={line.kind}>
            <td>{line.before??''}</td><td>{line.after??''}</td><td><code>{line.kind==='add'?'+ ':line.kind==='remove'?'- ':'  '}{line.text}</code></td>
          </tr>)}</tbody></table>
        </div></>:<p>No revised proposal was accepted from the planner.</p>}
    </section>)}
  </details>;
}
