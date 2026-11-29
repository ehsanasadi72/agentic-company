import type { OrgTemplatePreview } from './api';

const actionLabels = {
    add: 'Add',
    update: 'Update',
    conflict: 'Resolve conflict',
    already_present: 'Already present',
    retain_member: 'Keep existing Agent',
};

function display(value: unknown) {
    if (value === null) return '—';
    return typeof value === 'string' ? value : JSON.stringify(value, null, 2);
}

export default function TeamTemplateUpgrade({ review, version }: {
    review: NonNullable<OrgTemplatePreview['upgrade']>;
    version: number;
}) {
    return <div className="template-file-review">
        <p>Template version {review.from_version} → {version}</p>
        {!review.changes.length ? <p>The new version requires no changes to this Team.</p> :
            <dl>{review.changes.map(change => <div key={change.field}>
                <dt>{change.field} · {actionLabels[change.action]}</dt>
                <dd><span>Current</span><pre>{display(change.before)}</pre></dd>
                <dd><span>Incoming</span><pre>{display(change.after)}</pre></dd>
            </div>)}</dl>}
    </div>;
}
