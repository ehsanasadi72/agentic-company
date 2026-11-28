import { useEffect, useState, type FormEvent } from 'react';
import { ActionForm, useAccess } from './Access';
import { api, type CatalogEvidence, type StoreEnvironment, type StoreSite } from './api';
import { Icon } from './ui/Icon';
import './ProjectSites.css';

function CatalogLookup({ workspaceId, projectId, projectVersion, siteId, environment }: {
    workspaceId:string; projectId:string; projectVersion:number; siteId:string; environment:StoreEnvironment;
}) {
    const [status, setStatus] = useState<'configured'|'unconfigured'|null>(null);
    const [sku, setSku] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const [evidence, setEvidence] = useState<CatalogEvidence|null>(null);
    const [refresh, setRefresh] = useState(0);
    useEffect(() => {
        let current = true;
        setStatus(null);
        setError('');
        api.catalogStatus(workspaceId, projectId, siteId, environment.id).then(result => {
            if (current) setStatus(result.status);
        }).catch(cause => {
            if (current) setError(cause.message);
        });
        return () => { current = false; };
    }, [workspaceId, projectId, siteId, environment.id, refresh]);

    async function lookup(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (busy || status !== 'configured' || !sku.trim()) return;
        setBusy(true);
        setError('');
        setEvidence(null);
        try {
            setEvidence(await api.inspectCatalog(workspaceId, projectId, siteId, environment.id,
                sku.trim(), environment.version, projectVersion));
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : 'Catalog lookup failed.');
        } finally {
            setBusy(false);
        }
    }

    return <div className="store-catalog">
        {error && <p role="alert">{error}</p>}
        {status === null && !error && <p role="status">Checking catalog configuration…</p>}
        {status === 'unconfigured' && <p role="status">Catalog connection needs a read-only WooCommerce key for this Staging.</p>}
        {(status === 'unconfigured' || (status === null && error)) &&
            <button type="button" onClick={() => setRefresh(previous => previous + 1)}>Refresh connection status</button>}
        {status === 'configured' && <ActionForm permission="manage" onSubmit={lookup}>
            <label>Product SKU<input value={sku} maxLength={100} required disabled={busy}
                onChange={event => { setSku(event.target.value); setEvidence(null); setError(''); }}/></label>
            <button type="submit" disabled={busy || !sku.trim()}>{busy ? 'Reading catalog…' : 'Look up product'}</button>
        </ActionForm>}
        {evidence && <div className="store-catalog-result" role="status">
            <strong>{evidence.product?.name ?? 'No product found for that exact SKU'}</strong>
            {evidence.product && <p>{evidence.product.sku} · {evidence.product.type} · {evidence.product.status} · #{evidence.product.id}</p>}
            {evidence.variation_count > 0 && <details>
                <summary>Variations ({evidence.variations.length} of {evidence.variation_count})</summary>
                <ul>{evidence.variations.map(item => <li key={item.id}>{item.sku || 'No SKU'} · {item.status} · #{item.id}</li>)}</ul>
            </details>}
            <details><summary>Catalog evidence</summary><p>{evidence.origin} · {new Date(evidence.observed_at).toLocaleString()}</p>
                <code>{evidence.sha256}</code>
            </details>
        </div>}
    </div>;
}

function LinkRegisteredSite({workspaceId, projectId, projectName, onLinked}: {
    workspaceId: string; projectId: string; projectName: string; onLinked: () => void;
}) {
    const [sites, setSites] = useState<StoreSite[]>([]);
    const [after, setAfter] = useState<string>();
    const [cursor, setCursor] = useState<string|null>(null);
    const [selected, setSelected] = useState('');
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState('');
    const [retry, setRetry] = useState(0);
    useEffect(() => {
        let current = true;
        setLoading(true);
        setError('');
        api.workspaceSites(workspaceId, after).then(page => {
            if (!current) return;
            const active = page.items.filter(site => site.status === 'active');
            setSites(rows => after ? [...rows, ...active.filter(site => !rows.some(row => row.id === site.id))] : active);
            setCursor(page.next_cursor);
        }).catch(cause => { if (current) setError(cause.message); })
          .finally(() => { if (current) setLoading(false); });
        return () => { current = false; };
    }, [workspaceId, after, retry]);

    async function link(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!selected || saving) return;
        setSaving(true); setError('');
        try {
            await api.linkProjectSite(workspaceId, projectId, selected);
            onLinked();
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : 'Could not link the site.');
        } finally { setSaving(false); }
    }

    return <ActionForm permission="edit" onSubmit={link}>
        {loading && <p role="status">Loading registered sites…</p>}
        {error && <p role="alert">{error} <button type="button" onClick={()=>setRetry(value=>value+1)}>Refresh sites</button></p>}
        {!loading && !error && !sites.length && <p>No active sites on this page. A workspace administrator can register a site.</p>}
        {!!sites.length && <label>Site to link to <bdi>{projectName}</bdi><select value={selected} disabled={saving}
          onChange={event=>setSelected(event.target.value)}><option value="">Select a registered site</option>
          {sites.map(site=><option key={site.id} value={site.id}>{site.name} · {site.slug}</option>)}</select></label>}
        {cursor && <button type="button" disabled={loading || saving} onClick={()=>setAfter(cursor)}>Load more registered sites</button>}
        {!!sites.length && <button type="submit" disabled={!selected || saving || loading}>{saving ? 'Linking…' : 'Link site to project'}</button>}
    </ActionForm>;
}

export default function ProjectSites({ workspaceId, projectId, projectName, projectVersion, archived }: {
    workspaceId:string; projectId:string; projectName:string; projectVersion:number; archived:boolean;
}) {
    const access = useAccess();
    const [sites, setSites] = useState<StoreSite[]>([]);
    const [cursor, setCursor] = useState<string|null>(null);
    const [error, setError] = useState('');
    const [choosingSite, setChoosingSite] = useState(false);
    const [selection, setSelection] = useState<string|null>(null);
    const [loading, setLoading] = useState(true);
    const [after, setAfter] = useState<string|null>(null);
    const [refresh, setRefresh] = useState(0);

    useEffect(() => {
        let current = true;
        setError('');
        setLoading(true);
        api.projectSites(workspaceId, projectId, after ?? undefined).then(page => {
            if (!current) return;
            setSites(previous => after ? [...previous, ...page.items.filter(site => !previous.some(row => row.id === site.id))] : page.items);
            setCursor(page.next_cursor);
        }).catch(cause => { if (current) setError(cause.message); })
          .finally(() => { if (current) setLoading(false); });
        return () => { current = false; };
    }, [workspaceId, projectId, after, refresh]);

    return <section className="store-sites" aria-label="Store environments">
        <h3><Icon name="company"/> Store environments</h3>
        {error && <p role="alert">{error} <button type="button" onClick={() => setRefresh(previous => previous + 1)}>Retry</button></p>}
        {loading && <p role="status">Loading linked sites…</p>}
        {!loading && !error && !sites.length && <div><p>No site is linked to this project.</p>
          {!archived && access?.edit && <><button type="button" aria-expanded={choosingSite} onClick={()=>setChoosingSite(value=>!value)}>
            {choosingSite ? 'Close site selection' : 'Choose a registered site'}</button>
            {choosingSite && <LinkRegisteredSite workspaceId={workspaceId} projectId={projectId} projectName={projectName}
              onLinked={()=>{setChoosingSite(false);setRefresh(value=>value+1);}}/>}</>}
        </div>}
        <div className="store-sites-grid">{sites.map(site => <article key={site.id}>
            <h4>{site.name}{site.status === 'archived' && <small>Archived</small>}</h4>
            {!site.environments.length && <p>No environment is registered for this site.</p>}
            {site.environments.map(environment => <div className="store-environment" key={environment.id}>
                <div className="store-environment-heading">
                    <div><strong>{environment.kind === 'staging' ? 'Staging' : 'Production'}</strong>{environment.status === 'archived' && <small>Archived</small>}
                        <span>{new URL(environment.origin).hostname}</span>
                    </div>
                    {!archived && environment.kind === 'staging' && environment.status === 'active' && site.status === 'active' && access?.manage &&
                        <button type="button" aria-expanded={selection === environment.id}
                            onClick={() => setSelection(selection === environment.id ? null : environment.id)}>Inspect catalog</button>}
                </div>
                {environment.observed_at && <p className="store-environment-versions">WordPress {environment.platform_version || 'unknown'} · WooCommerce {environment.commerce_version || 'unknown'} · Theme {environment.theme_version || 'unknown'}
                    <time dateTime={environment.observed_at}>Observed {new Date(environment.observed_at).toLocaleDateString()}</time></p>}
                {!archived && environment.status === 'active' && site.status === 'active' &&
                    selection === environment.id && access?.manage &&
                    <CatalogLookup key={`${environment.id}:${environment.version}:${projectVersion}`} workspaceId={workspaceId}
                        projectId={projectId} projectVersion={projectVersion} siteId={site.id} environment={environment}/>}
            </div>)}
        </article>)}</div>
        {cursor && <button type="button" disabled={loading || after === cursor} onClick={() => setAfter(cursor)}>Load more sites</button>}
    </section>;
}
