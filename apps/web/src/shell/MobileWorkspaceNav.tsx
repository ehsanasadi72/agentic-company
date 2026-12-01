import { useEffect, useRef, useState, type MouseEvent } from 'react';
import { workspacePath, type WorkspaceTab } from '../routes';
import { workspaceAreas, workspaceSections } from '../workspaceNavigation';
import { Icon } from '../ui/Icon';
import { UiDrawer } from '../ui/Primitives';

export default function MobileWorkspaceNav({ workspaceId, active, navigate }: {
    workspaceId: string;
    active: WorkspaceTab;
    navigate: (path: string) => void;
}) {
    const dialog = useRef<HTMLDialogElement>(null);
    const trigger = useRef<HTMLButtonElement>(null);
    const navigating = useRef(false);
    const [isOpen, setIsOpen] = useState(false);
    const activeArea = workspaceSections.find(section => section.tab === active)?.area;
    useEffect(() => {
        if (dialog.current?.open) dialog.current.close();
        navigating.current = false;
        setIsOpen(false);
    }, [workspaceId]);
    useEffect(() => {
        const desktop = window.matchMedia('(min-width: 960px)');
        function closeOnDesktop(event: MediaQueryListEvent) {
            if (event.matches) dialog.current?.close();
        }
        desktop.addEventListener('change', closeOnDesktop);
        return () => desktop.removeEventListener('change', closeOnDesktop);
    }, []);
    function go(path: string, event: MouseEvent<HTMLAnchorElement>) {
        if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        navigating.current = true;
        dialog.current?.close();
        navigate(path);
    }
    return <nav className="workspace-mobile-menu" aria-label="Workspace navigation">
        <button ref={trigger} className="app-rail-toggle" type="button" aria-label="Open workspace navigation"
            aria-haspopup="dialog" aria-expanded={isOpen} onClick={() => {
                navigating.current = false;
                dialog.current?.showModal();
                setIsOpen(true);
            }}><Icon name="menu" size={18}/></button>
        <UiDrawer ref={dialog} returnFocusRef={trigger} shouldReturnFocus={() => !navigating.current}
            className="workspace-mobile-dialog" aria-label="Workspace sections"
            onClose={() => { navigating.current = false; setIsOpen(false); }}>
            <header><strong>Workspace sections</strong>
                <button type="button" onClick={() => dialog.current?.close()} aria-label="Close sections"><Icon name="close"/></button>
            </header>
            <div className="workspace-mobile-links">
                {workspaceAreas.map(area => {
                    const path = workspacePath(workspaceId, area.tab);
                    return <a key={area.area} href={path} onClick={event => go(path, event)}
                        aria-current={active === area.tab ? 'page' : activeArea === area.area ? 'true' : undefined}>
                        <Icon name={area.icon}/><span>{area.label}</span>
                    </a>;
                })}
            </div>
            <div className="workspace-mobile-related" aria-label="Related sections">
                {workspaceSections.filter(section => section.tab !== section.area).map(section => {
                    const path = workspacePath(workspaceId, section.tab);
                    return <a key={section.tab} href={path} onClick={event => go(path, event)}
                        aria-current={active === section.tab ? 'page' : undefined}>{section.label}</a>;
                })}
            </div>
            <a className="workspace-mobile-switch" href="/" onClick={event => go('/', event)}>All workspaces</a>
        </UiDrawer>
    </nav>;
}
