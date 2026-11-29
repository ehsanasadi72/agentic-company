import type { MissionTask } from './api';

export function taskGraphLayers<T extends Pick<MissionTask, 'id' | 'task_key' | 'prerequisite_ids'>>(tasks: T[]): T[][] | null {
  if (tasks.length > 80) return null;
  const byId = new Map(tasks.map(task => [task.id, task]));
  if (byId.size !== tasks.length) return null;
  const visiting = new Set<string>();
  const levels = new Map<string, number>();
  function level(id: string): number | null {
    if (levels.has(id)) return levels.get(id)!;
    const task = byId.get(id);
    if (!task || visiting.has(id)) return null;
    visiting.add(id);
    let depth = 0;
    for (const dependency of task.prerequisite_ids) {
      const required = level(dependency);
      if (required === null) return null;
      depth = Math.max(depth, required + 1);
    }
    visiting.delete(id);
    levels.set(id, depth);
    return depth;
  }
  for (const task of tasks) if (level(task.id) === null) return null;
  const layers: T[][] = Array.from({length: Math.max(...levels.values(), 0) + 1}, () => []);
  for (const task of tasks) layers[levels.get(task.id)!].push(task);
  for (const layer of layers) layer.sort((a, b) => a.task_key.localeCompare(b.task_key));
  return layers;
}
