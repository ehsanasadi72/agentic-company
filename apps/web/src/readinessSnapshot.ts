/** A readiness result belongs to one target, configuration and resolved access object. */
export type ReadinessScope = {
    workspaceId: string;
    conversationId: string;
    turnId?: string;
    outputTokens?: number;
    access: object | null;
    context: number;
};

export type ReadinessRequest = {scope: ReadinessScope};
export type ReadinessSnapshot<T> = {request: ReadinessRequest; data: T | null; error: string};

function sameScope(left: ReadinessScope | null, right: ReadinessScope): boolean {
    return !!left && left.workspaceId === right.workspaceId && left.conversationId === right.conversationId
        && left.turnId === right.turnId && left.outputTokens === right.outputTokens
        && left.access === right.access && left.context === right.context;
}

/** Local request fencing only; a quote is still checked by the server when confirmed. */
export function createReadinessGuard() {
    let observed: ReadinessScope | null = null;
    let active: ReadinessRequest | null = null;

    function observe(scope: ReadinessScope) {
        if (!sameScope(observed, scope)) active = null;
        observed = scope;
    }

    return {
        observe,
        begin(scope: ReadinessScope): ReadinessRequest {
            observe(scope);
            active = {scope};
            return active;
        },
        invalidate() { active = null; },
        current(request: ReadinessRequest | null | undefined, scope: ReadinessScope): boolean {
            return !!scope.access && !!request && active === request && sameScope(request.scope, scope);
        },
    };
}
