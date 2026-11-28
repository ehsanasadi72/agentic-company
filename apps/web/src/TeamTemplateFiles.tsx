import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ActionButton, ActionForm, useAccess } from './Access';
import { api, type OrgTemplate, type OrgTemplateImport } from './api';

type TemplateReview = Extract<OrgTemplateImport, { plan_sha256: string }>;

function downloadTemplate(template: OrgTemplate) {
    const { name, team_name, roles, edges } = template.definition;
    const portable = {
        format: 'agentic_company.organization-template.v1',
        definition: {
            name, team_name,
            roles: roles.map(({ key, title, capabilities, skills }) => ({ key, title, capabilities, skills })),
            edges: edges.map(({ source, target, kind }) => ({ source, target, kind })),
        },
    };
    const contents = JSON.stringify(portable, null, 2) + '\n';
    const url = URL.createObjectURL(new Blob([contents], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url;
    const filename = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'team-template';
    link.download = `${filename}${template.version ? `-v${template.version}` : ''}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function displayValue(value: unknown) {
    if (value === null) return '—';
    return typeof value === 'string' ? value : JSON.stringify(value, null, 2);
}

export default function TeamTemplateFiles({ workspaceId, templates, onSaved }: {
    workspaceId: string;
    templates: OrgTemplate[];
    onSaved: () => Promise<void>;
}) {
    const canManage = useAccess()?.manage;
    const [selection, setSelection] = useState('');
    const selected = templates.find(template => template.id === selection) ?? templates[0];
    const [file, setFile] = useState<File | null>(null);
    const [review, setReview] = useState<{ portable: unknown; plan: TemplateReview } | null>(null);
    const [message, setMessage] = useState('');
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const reviewHeading = useRef<HTMLHeadingElement>(null);

    useEffect(() => {
        if (review) reviewHeading.current?.focus();
    }, [review]);

    async function importTemplate(event: FormEvent) {
        event.preventDefault();
        if (!file || busy) return;
        setBusy(true);
        setError('');
        setMessage('');
        setReview(null);
        try {
            const portable: unknown = review ? review.portable : JSON.parse(await file.text());
            const result = await api.orgImportTemplate(workspaceId, portable, review?.plan.plan_sha256);
            if ('plan_sha256' in result) {
                setReview({ portable, plan: result });
            } else {
                setMessage(result.action === 'saved'
                    ? `Template saved as version ${result.version}.`
                    : `This template already exists as version ${result.version}.`);
                if (result.action === 'saved') await onSaved();
            }
        } catch (cause) {
            setError(cause instanceof SyntaxError ? 'Choose a valid JSON template file.'
                : cause instanceof Error ? cause.message : 'Template import failed.');
        } finally {
            setBusy(false);
        }
    }

    return <details className="organization-settings-group template-file-options">
        <summary>Import or export a team template</summary>
        <div className="organization-section">
            {selected && <div className="organization-form">
                <label>Template to export <select value={selected.id} onChange={event => setSelection(event.target.value)}>
                    {templates.map(template => <option key={template.id} value={template.id}>
                        {template.definition.name} ({template.builtin ? 'built-in' : `version ${template.version}`})
                    </option>)}
                </select></label>
                <button type="button" onClick={() => downloadTemplate(selected)}>Download JSON</button>
            </div>}
            {canManage && <ActionForm permission="manage" onSubmit={event => void importTemplate(event)}>
                <div className="organization-form">
                    <label>Template file <input type="file" accept=".json,application/json" disabled={busy}
                        onChange={event => {
                            setFile(event.target.files?.[0] ?? null);
                            setReview(null);
                            setError('');
                            setMessage('');
                        }}/></label>
                    {!review && <ActionButton permission="manage" type="submit" disabled={!file || busy}>
                        Review template file
                    </ActionButton>}
                </div>
                {review && <section className="template-file-review" aria-labelledby="template-file-review-title">
                    <h4 id="template-file-review-title" ref={reviewHeading} tabIndex={-1}>
                        {review.plan.definition.name} · version {review.plan.version}
                    </h4>
                    <p>Saving adds a template version. Existing teams and Agent profiles keep their settings.</p>
                    {review.plan.changes.length > 0 ? <dl>{review.plan.changes.map(change => <div key={change.field}>
                        <dt>{change.field}</dt>
                        <dd><span>Current template</span><pre>{displayValue(change.before)}</pre></dd>
                        <dd><span>Imported template</span><pre>{displayValue(change.after)}</pre></dd>
                    </div>)}</dl> : <p>{review.plan.definition.team_name} · {review.plan.definition.roles.length} roles · {review.plan.definition.edges.length} relationships</p>}
                    <div className="organization-form">
                        <ActionButton permission="manage" type="submit" disabled={busy}>Save reviewed template</ActionButton>
                    </div>
                </section>}
                {error && <p role="alert" className="organization-error">{error}</p>}
                {message && <p role="status">{message}</p>}
            </ActionForm>}
        </div>
    </details>;
}
