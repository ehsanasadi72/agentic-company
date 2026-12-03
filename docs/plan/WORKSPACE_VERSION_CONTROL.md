# Workspace Version Control and native Agentic GitOps

Status: proposed architecture extension, 2026-12-01. Inspected source: e3c2dc2d32a0296949447c9f9799a9fc46f77ad9. This is a new product scope, not implementation evidence. See [the extension backlog](ECOSYSTEM_EXTENSION.md), [protocol architecture](INTEROPERABILITY.md) and [identity architecture](KEYCLOAK_IDENTITY.md).

## Current implementation slice

[PR #60](https://github.com/ehsanasadi72/agentic-company/pull/60) implements initial immutable Agent profile history and scoped typed Agent/Skill revision inspection. See [M5 implementation status](M5_IMPLEMENTATION_STATUS.md) for what is present and [Codex handoff](CODEX_M5_HANDOFF.md) for acceptance. The remainder of this document is the target architecture; no commit/branch, run pin, release or activation capability is inferred from history alone.

## 1. Product decision

Build a first-party Git/GitLab-like control surface for a workspace's declarative organization, agents and reusable capabilities. The platform owns native runtime, registry, change review, testing and promotion. External Git hosting is optional interoperability, not required infrastructure. Follow [the existing architecture](ARCHITECTURE.md) and C1-C9 in [the contracts](CONTRACTS.md). Preserve all native permissions and exact effect approvals.

The product's normal work remains Home, Assistant, Work, Mission, Team and Knowledge. Advanced authoring lives in a workspace Version Control area, with contextual History/Diff links on resources. Do not copy every GitLab navigation item or create a second task system. GitLab's [protected change workflow](https://docs.gitlab.com/user/project/merge_requests/authorization_for_merge_requests/), [protection rules](https://docs.gitlab.com/user/project/repository/protect/) and [release/deployment model](https://docs.gitlab.com/user/get_started/get_started_deploy_release/) are references, not dependencies.

## 2. Three different histories

| Kind | Authority and semantics |
| --- | --- |
| Resource revision | Stable typed resource ID; immutable canonical definition, schema version, digest, parent references, author and reason; integer concurrency generation is a separate field |
| Workspace commit | Immutable reviewed tree of resource IDs and exact revision digests, parent commit(s), author, reason and scoped dependency lock |
| Workspace release | Immutable named/tagged commit plus resolved dependency manifest, evaluation evidence and compatibility metadata |
| Activation event | A protected channel/environment pointer changes by atomic compare-and-swap; record previous and new release and current authorization |
| Run / execution event | Append-only observed facts, receipts and attempts; pins the applicable release/revisions at admission; not rewound on rollback |
| Secret and live authorization | Managed outside repository; only opaque references/requirements appear in configuration; revocation, key rotation and session lifecycle are independent |

Version labels (including SemVer for published packages) are human-readable. Immutable IDs and canonical digests select exact content. A branch/tag name is never a substitute for a digest in an admitted run. Stable resource IDs survive activation and historical work links. A draft can be edited with generation checks; publishing a revision freezes its content. Do not fabricate historical revisions for mutable legacy rows.

## 3. Resource coverage

| Resource | First-class versioned definition | Not captured by the configuration repository |
| --- | --- | --- |
| Agent | Role, instructions, skill references, model requirements, capability requests, execution limits | Live grant, secret, session, ongoing job and private memory bytes |
| Skill / prompt | Manifest, instructions, references, safe assets, package digest | Executable permission and downloaded untrusted code execution |
| Tool / MCP endpoint | Input/output schema, effect classification, routing and catalog revision, trust requirements | OAuth tokens, private keys, live sessions, current grant decisions |
| Model profile | Provider/model identity and non-secret settings; policy and capability requirements | API key, account limits, dynamic pricing truth, provider weights |
| Workflow / routine | Typed steps, inputs, edges, trigger and bounds | Actual occurrences, external deliveries, queued work |
| Workspace / team / blueprint | Desired structure, stable relationships, role definitions, reusable templates | Current human membership, live session, private conversation contents |
| Knowledge / memory | Existing source and memory revision references where explicitly shareable; retrieval policy | Private contents by default, revoked or forgotten data, live indexes |
| Evaluation / execution policy | Test suite, dataset references, rubric, tool/step/budget requirements | Unredacted traces, live privilege assignment, financial ledger |

Reuse SkillRevisionRow/ActiveSkillRow/activation history in skills_api.py, existing team template and source/memory revisions, organization.py agent generation checks, model_profiles.py and mcp_registry.py expected_version checks. Inventory each authoritative type and migration separately. Start Agent immutable revisions using a single actual current snapshot, not inferred past content. Do not move all data into a generic JSON table without typed scope and integrity validation.

## 4. Repository boundary and Git interoperability

A workspace is a namespace with a logical configuration repository, not a backup of all DB rows. Nested project-private configuration may require a separate access-scoped repo/manifest: workspace branch, diff, commit ancestry, filenames, resource counts and dependency graph cannot leak inaccessible content. An authorized private object reference does not automatically grant access to its bytes. No cross-workspace content-addressed lookup or observable deduplication.

Example portable tree (format proposal, not current physical storage):

    workspace.yaml
    organization/teams/<stable-id>.yaml
    agents/<stable-id>/agent.yaml
    skills/<stable-id>/SKILL.md
    skills/<stable-id>/references/
    prompts/<stable-id>.md
    tools/<stable-id>.json
    mcp/<stable-id>.json
    models/<stable-id>.json
    workflows/<stable-id>.json
    policies/<stable-id>.json
    blueprints/<stable-id>.json
    evaluations/<stable-id>.json
    workspace.lock.json

Use typed canonical serializers; define JSON normalization, UTF-8, numeric encoding, schema version and stable hash input with golden tests. Do not equate Git blob/tree hashes with native digests. Native PostgreSQL transactions remain authority for scope, pointers and domain invariants. Use existing managed storage for large authorized blobs, verified length/digest, retention and quarantine. A real Git bridge later exports a deterministic tree and imports a reviewed candidate commit (including source Git SHA), initially using explicit offline import/export. Never allow a webhook or git push to activate a production release directly. Git mirroring is optional, with a declared direction and conflict handling; do not create a dual-master database/Git authority. Reject secrets, traversal, links, unsafe paths, unknown schema and oversized archives.

## 5. Native commit, branch and merge requests

Initial read/authoring API: scoped history, compare, draft edits and commit. Commit groups several typed resource changes under one reviewed tree; resolve every dependency to an exact version before candidate validation. Branch refs use CAS and append-only ref history. Support protected default branch, ordinary feature branch, common-ancestor comparison and typed three-way merge. No silent last-write-wins; conflicting instructions, IDs, dependency or policy changes require explicit conflict resolution. Require atomic head change and no partial resource mutation when merge fails.

A Change Request records source head, target base, proposed merge tree, author, linked existing work, explanation, typed diff, dependency impact, checks and review decisions. Recompute the candidate on target change; invalidate approvals and checks bound to the old candidate. Reviewers must have current authority on every required resource scope. Add scoped ownership rules (e.g. skills maintainer, security reviewer, platform maintainer), protected branch rules and optional independent human approval. Agent-authored reviews are advice, not human sign-off. Protected-rule modification and approval policy remain outside the branch's ability to grant itself authority. No force pushes for protected refs. Merge does not execute, spend, publish externally or activate.

## 6. Evaluation CI for an agentic repository

A pipeline definition is versioned configuration; execution uses bounded native workers and evidence, not untrusted arbitrary shell/YAML. Initial checks: canonical schema, referential integrity, scope and grant-impact, secret scan, dependency compatibility, prompt/tool injection fixtures, deterministic behavior, cost/latency ceilings, model capability and skill regressions. Later run paired real-model evaluations with pinned inputs, model identity, parameters, sampling repetitions, dataset/rubric, budgets, traces and confidence/limitations. Fixture PASS is not live-provider PASS; required skips or missing data are not success. Gates pin exact candidate tree, policy generation and scope, and do not silently reuse incomparable evaluations.

Provide an impact graph (which agents/workflows/releases use a changed skill/model/tool); list blocked dependents and test only affected paths when safe. Keep all mandatory security gates regardless of optimization. Provide diff of prompt, typed configuration, dependency changes and observed evaluation metrics. No automatic self-promotion.

## 7. Release and environment management

A release manifest locks all transitive resource dependencies and compatible schema versions, not just top-level Agent version. Include model configuration identity, tool schema, catalog revision, prompt/skill versions, policy/blueprint definitions and evaluation results. Live provider price and authorization are checked again. A release manifest cannot contain secrets. Content hashes are immutable; release tag cannot be silently repointed.

Development/Sandbox, Staging and Production are logical protected activation channels. Initially use separate sandbox fixture scopes with isolated output, data and tool access, synthetic credentials and hard cost bounds; do not imply real infrastructure isolation from a label. Later add isolated preview workspaces, opt-in shadow runs, canary selection with a stable cohort and bounded budgets, and controlled promotion. Shadow does not duplicate external effects. A promotion transaction preflights the whole lock and compatibility, checks current permissions and expected channel generation, and switches the single channel pointer atomically. Release, merge, activation and external delivery are separate approvals.

New runs pin release and exact resource revisions. In-flight runs keep their admitted configuration but must still satisfy current scope, revoked grants, credential, policy ceilings and stop controls. A stale completion is fenced. A rollback is a new reviewed activation to a previous compatible release, not a reset of commits, task state, evidence, memberships, revoked grants, cost or external effects. If dependencies are withdrawn, data forgotten or model/provider unavailable, block activation and show remediation. An emergency security stop is independent of the release pointer. Runtime schema/data migration and restore require separate operations and backups.

## 8. UX and distinctive product features

- Workspace Version Control: overview, commits, branches, change requests, evaluation pipelines, releases, environments, dependency graph and audit links. Keep only primary action and useful summary visible by default; advanced details open from context.
- Agent Studio: active version, draft, history, compare, test and propose release. Resource detail deep-links to exact version. Show changed permissions as requested capabilities, not granted authority.
- Workspace Release Center: review multiple changes atomically, see release notes, checks, pinned dependency lock, active environment and safe rollback preview.
- AI Change Requests: an agent identifies a repeated failure, proposes an improved skill/prompt/workflow on a branch, runs a permitted evaluation, submits a diff with evidence. Authorized humans approve and promote. No self-granted tools, budget or authority.
- Company replay and reproducibility: open a historical run with release, exact config/source references, actual tool/model receipts and outcome. Replay in a synthetic sandbox, never repeat a real effect by default. Exact inference reproducibility is not guaranteed by pinned configuration; report provider variability and missing/revoked inputs.
- Fork/template: export an explicitly shareable reviewed configuration bundle, import into a new workspace without users, secrets, live permissions or history. Resolve local credentials, dependencies, grants and budget separately.
- Registry: private publish/install/upgrade with release notes, usage/impact and immutable versions. Public packages are untrusted metadata until provenance, license, safety checks and local approval complete.

Preserve accepted visual reference and existing application routes. Use the existing design skills. Provide desktop/mobile/keyboard, light/dark, loading, forbidden, empty, stale and conflict cases. Do not insert fictional running agents, fake passing pipelines or fabricated commit history.

## 9. Required failure evidence

Test simultaneous commits, stale heads and merge targets, cross-scope references and list/diff leakage, malformed or oversized imports, revoked skill/tool/source, stale approval and check, failed evaluation, activation atomicity, interrupted promotion, running old release, expired credential, unknown external effect, restoration after upgrade and deterministic export. Add PostgreSQL concurrency/role tests and a real-browser path: branch -> edit -> commit -> change request -> checks -> review -> release -> activate -> inspect a run -> safe rollback. Test a multi-resource change, not only one prompt. No phase gate passes until the named required evidence exists.

## Implementation checkpoint — PR #61

Agent/Skill tree repository, branches and exact reviewed merge have source implementations ([status](M5_IMPLEMENTATION_STATUS.md), [Codex handoff](CODEX_M5_HANDOFF.md)). All remaining resource adapters, run/release pins, owner/publisher rules, releases, protected activation/rollback and external bridge stay planned. Do not equate history or a merge with activation.

### Offline Git bridge implementation checkpoint

[PR #67](https://github.com/ehsanasadi72/agentic-company/pull/67) adds a separate operator-side local bare Git bridge and verified object proof import into the native repository. Only the exact canonical same-workspace reference manifest is supported. See [CONFIG_GIT_BRIDGE.md](CONFIG_GIT_BRIDGE.md). The API never runs Git, stores Git credentials or trusts external Git authors as native reviewers; the native branch and release policy remain authoritative.
