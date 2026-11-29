import { useEffect, useState } from 'react';
import { ActionButton, ActionForm, useAccess } from './Access';
import { api, type BudgetCurrency, type Checkout, type ModelBudget, type ProjectExecution } from './api';
import { formatBudgetUsd, formatModelAmount, parseBudgetUsd } from './budgetAmounts';

export default function ProjectExecutionSetup({ workspaceId, projectId, archived }: {
    workspaceId:string; projectId:string; archived:boolean;
}) {
    const access = useAccess();
    const [open, setOpen] = useState(false);
    const [generation, refresh] = useState(0);
    const [execution, setExecution] = useState<ProjectExecution|null>(null);
    const [budget, setBudget] = useState<ModelBudget|null>(null);
    const [currency, setCurrency] = useState<BudgetCurrency>('USD');
    const [checkouts, setCheckouts] = useState<Checkout[]>([]);
    const [actor, setActor] = useState('');
    const [amount, setAmount] = useState('');
    const [checkoutId, setCheckoutId] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const manage = !!access?.manage;
    useEffect(() => {
        if (!open || !access?.edit) return;
        let current = true;
        setExecution(null);
        setError('');
        const adminReads = manage ? Promise.all([api.projectBudget(workspaceId, projectId, currency),
            api.checkouts(workspaceId), api.authSession()]) : Promise.resolve(null);
        Promise.all([api.projectExecution(workspaceId, projectId), adminReads]).then(([data, admin]) => {
            if (!current) return;
            setExecution(data);
            if (admin) {
                setBudget(admin[0]);
                const limit = admin[0].limit_microcredits ?? admin[0].limit_microusd;
                setAmount(limit == null ? '' : formatBudgetUsd(limit));
                setCheckouts(admin[1].filter(item => item.state === 'ready' && item.revision_sha && item.stack?.method === 'static_file_inspection'));
                setActor(admin[2].mode === 'local' ? 'local-operator' : admin[2].identity_id ?? '');
            }
        }).catch(cause => { if (current) setError(cause instanceof Error ? cause.message : 'Project setup unavailable.'); });
        return () => { current = false; };
    }, [open, access?.edit, manage, generation, workspaceId, projectId, currency]);
    async function apply(save: () => Promise<unknown>) {
        if (busy) return;
        setBusy(true);
        setError('');
        try {
            await save();
            refresh(value => value + 1);
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : 'Project setup could not be saved.');
        } finally {
            setBusy(false);
        }
    }
    if (!access?.edit) return null;
    const limit = parseBudgetUsd(amount);
    const selected = checkouts.find(item => item.id === checkoutId);
    const binding = execution?.checkouts.find(item => item.checkout_id === checkoutId);
    return <details className="project-execution" onToggle={event => setOpen(event.currentTarget.open)}>
        <summary>Project execution</summary>
        {open && <>
            {!execution && !error && <p role="status">Loading execution settings…</p>}
            {error && <p role="alert">{error} <button type="button" onClick={() => refresh(value => value + 1)}>Refresh settings</button></p>}
            {execution && <>
                <p>{execution.can_execute ? 'You can start conversations scoped to this project.' : 'Your account has no execution access for this project.'}</p>
                {manage && actor && <ActionButton permission="manage" type="button" disabled={busy || (archived && !execution.own_executor?.enabled)}
                    onClick={() => void apply(() => api.setProjectExecutor(workspaceId, projectId, actor,
                        execution.own_executor?.version ?? 0, !execution.own_executor?.enabled))}>
                    {execution.own_executor?.enabled ? 'Revoke my execution access' : 'Enable my execution access'}
                </ActionButton>}
                {manage && <label>Project budget currency <select value={currency} disabled={busy} onChange={event => setCurrency(event.target.value === 'codex_credit' ? 'codex_credit' : 'USD')}>
                    <option value="USD">USD</option><option value="codex_credit">Codex credits</option>
                </select></label>}
                {manage && budget?.currency === currency && <>
                    <p>{budget.configured ? `Recorded ${formatModelAmount(budget.spent_microcredits ?? budget.spent_microusd, currency)} · Reserved ${formatModelAmount(budget.reserved_microcredits ?? budget.reserved_microusd, currency)}` : 'Project budget required before execution.'}</p>
                    <ActionForm permission="manage" onSubmit={event => {
                        event.preventDefault();
                        if (limit !== null) void apply(() => api.setProjectBudget(workspaceId, projectId, budget.version, limit, currency));
                    }}>
                        <label>Project budget in {currency === 'USD' ? 'USD' : 'Codex credits'} <input value={amount} inputMode="decimal" maxLength={15} onChange={event => setAmount(event.target.value)}/></label>
                        <button type="submit" disabled={archived || busy || limit === null}>Save project budget</button>
                    </ActionForm>
                </>}
                {manage && !archived && checkouts.length > 0 && <ActionForm permission="manage" onSubmit={event => {
                    event.preventDefault();
                    if (selected?.revision_sha) void apply(() => api.setProjectCheckout(workspaceId, projectId,
                        selected.id, binding?.version ?? 0, true, selected.revision_sha!));
                }}>
                    <label>Reviewed checkout <select value={checkoutId} onChange={event => setCheckoutId(event.target.value)}>
                        <option value="">Choose a checkout</option>
                        {checkouts.map(item => <option key={item.id} value={item.id}>{item.revision_sha?.slice(0,12)} · {item.stack?.technologies.join(', ') || 'Repository'}</option>)}
                    </select></label>
                    <button type="submit" disabled={busy || !selected?.revision_sha || (binding?.enabled && binding.revision_sha === selected?.revision_sha)}>Authorize checkout</button>
                </ActionForm>}
                {!!execution.checkouts.length && <ul>{execution.checkouts.map(item => <li key={item.checkout_id}>
                    <code>{item.revision_sha.slice(0,12)}</code> · {item.enabled ? 'Authorized' : 'Revoked'}{' '}
                    {manage && item.enabled && <ActionButton permission="manage" type="button" disabled={busy}
                        onClick={() => void apply(() => api.setProjectCheckout(workspaceId, projectId,
                            item.checkout_id, item.version, false, item.revision_sha))}>Revoke checkout</ActionButton>}
                </li>)}</ul>}
            </>}
        </>}
    </details>;
}
