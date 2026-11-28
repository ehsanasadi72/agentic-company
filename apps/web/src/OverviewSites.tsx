import {useState, type MouseEventHandler} from 'react';
import type {OverviewResources} from './api';
import {agentPath, workspacePath} from './routes';
import {Icon} from './ui/Icon';
import {UiPanel} from './ui/Primitives';

export default function OverviewSites({workspaceId, sites, open}: {
    workspaceId: string;
    sites: NonNullable<OverviewResources['sites']>;
    open: (path: string) => MouseEventHandler<HTMLAnchorElement>;
}) {
    const [selectedId, setSelectedId] = useState<string>();
    const selected = sites.items.find(site => site.id === selectedId) ?? sites.items.find(site => site.staging_count > 0) ?? sites.items[0];
    const projectsPath = workspacePath(workspaceId, 'projects');
    if (!selected) return null;

    return <UiPanel className="overview-sites" aria-label="Site relationships">
        <header className="ux-dashboard-section-head">
            <h2><Icon name="company" size={18}/> Stores &amp; projects</h2>
            <a href={projectsPath} onClick={open(projectsPath)}>All projects <Icon name="chevronRight" size={14}/></a>
        </header>
        <div className="overview-site-map">
            <div className="overview-site-selector" role="group" aria-label="Registered sites">
                {sites.items.map(site => <button type="button" key={site.id} aria-pressed={site.id === selected.id}
                    onClick={() => setSelectedId(site.id)}><span/><strong dir="auto">{site.name}</strong><Icon name="chevronRight" size={15}/></button>)}
            </div>
            <div className="overview-site-detail" role="region" aria-label={`${selected.name} site details`}>
                <div className="overview-site-detail-head">
                    <h3 dir="auto">{selected.name}</h3>
                    <div className="overview-site-environments" role="group" aria-label="Registered environments">
                        {selected.staging_count > 0 && <span data-kind="staging">{selected.staging_count} Staging</span>}
                        {selected.production_count > 0 && <span data-kind="production">{selected.production_count} Production</span>}
                        {!selected.staging_count && !selected.production_count && <span>No active environments</span>}
                    </div>
                </div>
                {selected.projects.length ? <ul className="overview-site-links">
                    {selected.projects.map(project => {
                        const path = workspacePath(workspaceId, 'projects', project.id);
                        return <li key={project.id}>
                            <a href={path} onClick={open(path)}><Icon name="project" size={15}/><strong dir="auto">{project.name}</strong><Icon name="chevronRight" size={14}/></a>
                            {project.agents.length > 0 && <div className="overview-site-owners" role="group" aria-label="Recorded task owners">
                                {project.agents.map(agent => {
                                    const agentLink = agentPath(workspaceId, agent.id);
                                    return <a key={agent.id} href={agentLink} onClick={open(agentLink)}><Icon name="agent" size={13}/><span dir="auto">{agent.name}</span></a>;
                                })}
                            </div>}
                        </li>;
                    })}
                </ul> : <p className="ux-dashboard-clear">{sites.truncated ? 'Project links are limited in this preview.' : 'No active project is linked yet.'}</p>}
            </div>
        </div>
        {sites.truncated && <p className="overview-preview-note">Some sites or links are outside this preview.</p>}
    </UiPanel>;
}
