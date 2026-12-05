# Architecture

## Current application

The browser talks to the FastAPI service over the same origin. PostgreSQL stores application state, provenance, authorization and queue records. Agents are workspace business identities. They have separately configured models, Skills and tool grants. Humans authenticate with OIDC in the server profile and receive workspace grants.

- **Work and execution:** a Project can group Goals, Tasks and Missions. A Mission can generate a versioned task plan. Dependencies, ownership, model run state and external effects have their own records. A task's business status is distinct from the status of a model response.
- **Work outputs:** the read-only Workspace deliveries collection projects existing reports, code proposals, applied edits, QA receipts and owner-authorized research exports. It retains distinct byte/receipt identities and exact review facts rather than storing duplicate artifacts or inventing document revisions. Existing download and export handlers reauthorize content; persisted document versions are a separate DEL-02 capability.
- **Identity invitations:** exact OIDC issuer/subject identity, one reviewed Workspace role, finite expiry and a hashed one-time secret; shared membership locking serializes creation, consumption, direct grants, revocation and archive changes. The invitation table is API-only and the audit contains no token. No outbound delivery or email matching is enabled.
- **Native read admission:** opt-in private conversation bundles bind exact reviewed grant, scope, context, configuration, price/capacity and spend pins to a versioned immutable Run policy. Sequential model/tool dispatch rechecks current authority and finite limits using committed call fences and receipts. The legacy path stays independent; no new write or delegation permission is granted.
- **Worker boundaries:** model, Git, execution and QA processes run independently. Deployment supports separate database roles. Git workers have the repository credentials they need. Functional QA reads selected source and test files in an offline container and produces review evidence tied to the exact revision.
- **Model-call provenance:** the existing send fence records bounded metadata for the canonical application payload and exact preceding tool receipts. Private Run inspection rechecks current context authority before exposing this evidence. A recorded fence is not proof of provider receipt; historical missing manifests remain explicit.
- **Knowledge:** sources and Skill revisions retain provenance. Model reads check the effective Agent and Project scope. The app records the bytes or revision used and rechecks the relevant permissions on replay and export. Federated Work search pages the current bounded authorized Knowledge ranking independently of Task and document pages; exact citation anchors and every returned citation are reauthorized, without increasing model-context limits.
- **Version history:** migration 0119 and the Agent profile write transactions preserve immutable workspace-scoped current-generation snapshots. Skill history references existing revisions rather than copying them. Scoped history/diff checks exact content identity; historical snapshots do not restore live membership, credentials, grants or active runtime configuration.
- **External effects:** registry entries describe tool contracts and permissions. Read tools use bounded, approved destinations. Protected changes require approval bound to the requested target and artifact. Unknown outcomes remain available to inspect or reconcile without blindly repeating the effect.
- **Operations:** OIDC membership changes and authorization events are auditable. Durable model diagnostics expose current queue counts, age of the oldest queue entry, and bounded reason counts. Provider usage and budget settlements remain separate from work outcomes.

The [deployment guide](DEPLOYMENT.md) describes the Local and OIDC profiles. [Public readiness](PUBLIC_READINESS.md) tracks the intended extension and production paths.

## Native authority boundary

The work domain, native admission, scoped context, run state, external effects and exact decisions remain under application authority. Model endpoints supply inference, and external protocols expose reviewed capabilities. The development candidate adds scoped run inspection and action readiness; this does not establish a universal executor or full budget coverage for every retained direct path. See the [current action-path map](plan/ACTION_PATHS.md) and [capability inventory](FEATURES.md).

## Target architecture

![Native-first target architecture](assets/program-architecture.svg)

The target extends the current implementation with [mission contracts and verified delivery](plan/EXECUTION_ASSURANCE.md), [workspace version control](plan/WORKSPACE_VERSION_CONTROL.md), [registries and protocol gateways](plan/INTEROPERABILITY.md) and [Keycloak integration](plan/KEYCLOAK_IDENTITY.md). See the [unified roadmap](plan/PROGRAM_ROADMAP.md). This diagram is a target, not a deployment topology or claim of current capability. The mission contract, native harness and verified delivery define the core flow; Workspace GitOps, native registries, AgentOps and identity/policy govern it. Protocol adapters are optional and do not own the work state.

### Native configuration version control (M5)

`config_repository.py` and `config_changes.py` use scoped immutable revision refs and hashed trees, bounded DAG traversal, serialized workspace writes, CAS and immutable human/local decision records. 0120/0121 add dedicated history tables. The API role can move only narrow pointers/state; workers have no new grant. No configuration repository commit or merge modifies active domain configuration, runtime authority, external Git, or release state.

### Native routine templates (M4)

0122 adds scoped `routines`, immutable `routine_versions` and append-only `routine_events`. Owner and independent review operations are serialized with Workspace membership/archive writes and use exact version/generation/request binding. Model configuration, declared price/capacity and budget checks reuse existing owners without exposing credentials. `routine_scheduler.py` is a deterministic preview helper only; no worker role has been granted access and no dispatch/occurrence path is enabled.

### Native offline Workbench job bridge

[PR #68](https://github.com/ehsanasadi72/agentic-company/pull/68) introduces immutable human-associated Run jobs and signed terminal receipts (0125). A finite administrator-approved source/capability/image grant controls queue admission; the owner explicitly transfers the exact bundle to a separate operator runner. The API holds only the configured runner public key, verifies signature, scope, source and output bytes, and reauthorizes result visibility. The runner alone receives the Docker socket and signing key (neither is mounted inside the sandbox). This initial integration is not a model-callable tool, online worker or functional QA. See [Workbench job guide](plan/WORKBENCH_JOB_BRIDGE.md).

### Interop provenance follow-up (M6)

Migration 0128 adds immutable admin-reviewed static OpenAPI GET imports, exact native HTTP read grant provenance, and CloudEvents operator-pull outbox/ack records. The native grant remains execution authority and the URL allowlist remains current. Event capture is transactional with the authenticated native occurrence; acknowledgment is operator-reported, not external execution or delivery evidence. No external runtime or automatic outbound event dispatch is required.

### Native candidate evaluation (M7)

Migration 0129 adds API-only immutable suite/version/decision/stop and exact candidate evaluation receipt/review records. The engine reuses native configuration trees and dependency edges, runs bounded structural and synthetic policy checks, and records missing required external evidence as not_run. Native configuration merge and release paths recheck evaluated candidates and live reviewers; optional operator policy requires evaluation for all changes. The isolated Arena does not call models or external tools. See [M7 implementation status](plan/M7_IMPLEMENTATION_STATUS.md).

### Native evaluation and reviewed memory (M7)

Native configuration comparison receipts pin the exact candidate and reviewed suite, and block evaluated merge/release on missing required evidence, regression, stop or stale scope. Isolated structural and synthetic policy results are not live-model quality or runtime acceptance. Migration 0130 records private reply-excerpt proposal identity and an immutable owner decision; acceptance uses the native memory writer in the same transaction. Derived memory revalidates settled reply and current recorded references. Memory Studio reads bounded visible relationships and exact revision history/diff without creating execution authority. See [M7 implementation status](plan/M7_IMPLEMENTATION_STATUS.md).

### MCP protected-resource discovery and shared App sessions

The private native MCP service endpoints expose path-bound OAuth resource metadata without resource existence or credential disclosure. Existing service-token and exact native grant policy stays authoritative. Migration 0131 stores bounded hashed MCP App transport sessions shared by replicas with matching security configuration; current native reviewer and proposal scope is revalidated on each request. This is not a token issuer or runtime authorization layer.

The Skill improvement comparison now pins a versioned immutable suite and exact native Run/evidence identities. The legacy visual profile remains interpretable; the writing/research profile uses fixed synthetic required cases and independent human review. Live provider evaluation remains an explicit native admitted Run.

Conversation compaction is opt-in per unstarted ordinary private turn. Migration 0133 stores exact reviewed extraction and cutoff identities; native transcript construction and worker dispatch reconstruct the bounded derived context while retaining canonical history and current constraints. The initial profile is extractive, not automatic model summarization.

### Evaluated Skill improvement boundary (M7)

An exact reviewed pinned-suite comparison may be explicitly staged into a clean unprotected native configuration branch. The pending Skill revision and change are bound by immutable provenance (0134). Independent native evaluation and review precede protected merge; activation remains explicit and checks current protected-tree membership. Private feedback remains private; no automatic activation is implied.

### Native routine admission (M4)

Migration 0135 adds immutable one-occurrence native admission. Explicitly selected reviewed owner-admitted definitions pin the native full context reservation, exact model/rate/capacity and active Skill snapshot. The owner confirms each existing occurrence and its exact reservation; native chat preparation, budget reservation and occurrence link are atomic. Prior unsettled/unknown/paused runs prevent overlap. Shared routine-state transaction locking and live owner/reviewer/version checks fence native claim and first send; a pause after the committed send fence does not imply cancellation of an in-flight provider request. Routine payloads cannot select tools or effects. Automatic admission and verified delivery are not supplied by this slice.

The opt-in automatic schedule profile requires explicit owner provider-spend consent and independent exact routine review. A bounded keyset scheduler in the trusted PostgreSQL API control plane (disabled by default) atomically materializes one current slot and admits its native Run; the ordinary model worker remains the sole provider sender and recovery owner. No automatic event dispatch, catch-up, or model capability expansion.

### Agent Skills interchange

The package boundary distinguishes native canonical archives from explicitly selected Agent Skills named-directory ZIPs. Both retain bounded inert bytes, immutable archive/manifest digests and independent exact native advisory review. The standard profile validates YAML metadata without constructing arbitrary objects or following aliases, preserves original metadata for inspection, and maps only the normalized Markdown instruction body into a pending native revision. Optional tools and scripts are not runtime authority. Export is deterministic and exact-revision-bound.
