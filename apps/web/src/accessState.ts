export type Capabilities = {mode: string; role: string; role_source?: "platform" | "manual" | "managed" | "local"; managed_fresh_for?: number | null; edit: boolean; review: boolean; manage: boolean; operations: {method: string; route: string}[]};
const cache = new Map<string, Capabilities>();
export function setAccess(id: string, data: Capabilities | null) { if (data) cache.set(id, data); else cache.delete(id); }
export function clearAccess() { cache.clear(); }
export function routeMatches(template: string, path: string): boolean {
  const expected = template.split('/'); const actual = path.split('/');
  return expected.length === actual.length && expected.every((part, i) => /^\{\w+\}$/.test(part) ? !!actual[i] : part === actual[i]);
}
export function permitsRequest(method: string, path: string): boolean {
  const pathname = path.split(/[?#]/, 1)[0];
  const id = pathname.split('/')[3];
  const data = cache.get(id);
  return !!data?.operations.some(op => op.method === method && routeMatches(op.route, pathname));
}
