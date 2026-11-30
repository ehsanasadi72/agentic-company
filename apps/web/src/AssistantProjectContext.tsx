import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { api, type ProjectContext } from './api';
import { readContextVersion } from './pendingReads';
import { UiButton } from './ui/Primitives';
import './AssistantProjectContext.css';

export default function AssistantProjectContext({ workspaceId, project, onChange, disabled }: {
    workspaceId: string;
    project: ProjectContext | null;
    onChange: (project: ProjectContext | null) => void;
    disabled?: boolean;
}) {
    const fieldId = useId();
    const generation = useRef(0);
    const [projects, setProjects] = useState<ProjectContext[]>([]);
    const [cursor, setCursor] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);
    const [failed, setFailed] = useState(false);
    const load = useCallback(async (after?: string) => {
        const ticket = ++generation.current;
        const version = readContextVersion();
        const current = () => ticket === generation.current && version === readContextVersion();
        setLoading(true);
        setFailed(false);
        try {
            const page = await api.projects(workspaceId, after);
            if (!current()) return;
            const active = page.items.filter(item => item.workspace_id === workspaceId && item.status === 'active');
            setProjects(previous => after ? [...previous, ...active] : active);
            setCursor(page.next_cursor);
        } catch {
            if (current()) setFailed(true);
        } finally {
            if (current()) setLoading(false);
        }
    }, [workspaceId]);
    useEffect(() => {
        const refresh = () => {
            setProjects([]);
            setCursor(null);
            void load();
        };
        const expire = () => {
            generation.current++;
            setProjects([]);
            setCursor(null);
            setLoading(false);
            setFailed(false);
        };
        refresh();
        window.addEventListener('agentic_company:permissions-refresh', refresh);
        window.addEventListener('agentic_company:session-expired', expire);
        return () => {
            generation.current++;
            window.removeEventListener('agentic_company:permissions-refresh', refresh);
            window.removeEventListener('agentic_company:session-expired', expire);
        };
    }, [load]);
    const retained = project && !projects.some(item => item.id === project.id);
    return <div className="assistant-project-context">
        <label htmlFor={fieldId}>Project context</label>
        <select id={fieldId} value={project?.id ?? ''} disabled={disabled} dir="auto" aria-describedby={project ? fieldId + '-help' : undefined}
            onChange={event => onChange(projects.find(item => item.id === event.currentTarget.value) ?? null)}>
            <option value="">No project selected</option>
            {retained && <option value={project.id}>{project.name}</option>}
            {projects.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
        {project && <small id={fieldId + '-help'}>Included as background in your request.</small>}
        {loading && <small role="status">Loading projects…</small>}
        {failed && <div className="assistant-project-context-error" role="alert">
            <span>Could not load projects.</span>
            <UiButton variant="quiet" disabled={disabled} onClick={() => void load(cursor ?? undefined)}>Retry</UiButton>
        </div>}
        {cursor && !failed && <UiButton variant="quiet" disabled={disabled || loading} onClick={() => void load(cursor)}>More projects</UiButton>}
    </div>;
}
