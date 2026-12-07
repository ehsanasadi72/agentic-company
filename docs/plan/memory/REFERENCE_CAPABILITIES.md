# Native Memory: Reference Capabilities and Target Inventory

## Status and purpose

- Research snapshot: **2026-12-07**.
- Document state: **planning only**. Every native capability in this document is a proposed development target, not a declaration of implementation or acceptance.
- Scope: Hindsight, Mem0, Zep/Graphiti, Letta, Cognee and **garrytan/gbrain** as reference designs for Agentic Company's native memory program.
- Evidence level: official documentation and repository material reviewed by the planning team. No comparison product was installed, benchmarked or operationally validated for this document.
- Ownership: ChatGPT owns design and production development; Codex owns test implementation/execution, builds, deployment exercises and acceptance evidence.

This inventory records useful capabilities and their boundaries. It does not rank a universal winner, commit the project to adopting any vendor, or assert that all editions of a product provide the same features. A documented feature is a source of design ideas, not proof that our native implementation has passed an equivalent gate.

These inventory identifiers are separate from canonical program cards. Adding this document does not change the existing **171-card** program denominator, historical acceptance evidence or any accepted state. Existing native source coverage must be established by the repository baseline review; a proposed row does not mean that no related source already exists.

## Comparison rules

1. **Memory and execution are separate responsibilities.** A complete agent harness owns the execution loop, tools, permissions, budgets and recovery. A memory subsystem can supply evidence and procedures without acquiring that authority. Our memory program integrates with the existing native harness.
2. **Graphs have different meanings.** Entity co-occurrence, typed relations, graph traversal, temporal graphs and bounded rule evaluation are different capabilities. None is automatically equivalent to a general KAG implementation.
3. **RAG, context assembly and caching are different mechanisms.** Retrieval selects evidence. Active memory decides what stays in context. CAG/provider prompt or KV caching concerns reuse of prepared context; a saved profile or a cached answer does not establish that capability.
4. **Time has several meanings.** Event time, valid time, recording time, expiration and query reference time need separate fields and semantics. Temporal ranking alone does not establish bitemporal historical-state reconstruction.
5. **Inference is not source evidence.** Extracted facts, reflections, predictions and learned procedures must retain their derivation and confidence. Agent review and human approval remain distinguishable.
6. **Forgetting has several outcomes.** Expiration, invalidation, access revocation, withdrawal from retrieval, physical erasure and removal from backups are separate contracts.
7. **Availability is versioned.** Before implementing an adapter, record the exact product, edition, API and source version. Branch URLs and documentation sites below are snapshots of research, not immutable dependency pins.

## Reference overview

| Reference | Useful emphasis | Material comparison boundary | Evidence |
| --- | --- | --- | --- |
| Hindsight | Retain/recall/reflect, evidence-derived observations, standing summaries and operation telemetry | Memory banks and reflection do not establish a general execution harness; optional defenses have defined scope | H1-H4 |
| Mem0 | Durable fact extraction, scoped retrieval, entity signals and memory lifecycle | Current OSS differs from older external-graph integrations and from Platform graph/synthesis features | M1-M5 |
| Zep / Graphiti | Temporal graphs, history-preserving updates, governed context and procedural learning | Graphiti is the OSS framework; Zep adds a managed product. Agent Skills availability depends on deployment | Z1-Z5 |
| Letta | Persistent agents, active/deep memory hierarchy, editable Git memory and background dreaming | Current MemFS and the legacy V1 core/archive APIs are different surfaces; search and sharing differ by setup | L1-L5 |
| Cognee | Document-to-memory pipelines, hybrid graph recall, session consolidation and portable typed exchange | Current APIs and deprecated Memify behavior must not be mixed; embedded and shared deployments differ | C1-C7 |
| GBrain | Shared cited memory through MCP, portable pages, explicit memory verbs and operational receipts | It complements an external harness; Markdown export is not a full backup; forgetting and purge differ | G1-G5 |

## Documented capabilities and caveats

### Hindsight

The repository describes retain, recall and reflect operations, combining semantic, lexical, graph and temporal retrieval. Its vocabulary includes world facts, experiences, observations and mental models. Banks, SDKs, REST, MCP and self-hosting provide integration options; these do not imply that Hindsight runs the application's complete agent lifecycle. **[H1]**

Observations consolidate supporting memories and can be separated by tags. Deletion invalidates affected derived observations so surviving evidence can be processed again. This motivates explicit source-to-derivative dependencies; tags still require an authorization policy. **[H2]**

Monitoring includes Prometheus/OpenTelemetry and operation/model metrics. Optional Memory Defense applies pattern-based redact/block rules to future ingestion, is disabled by default, and does not retroactively sanitize stored content. It should not be described as comprehensive injection resistance or universal sensitive-data detection. **[H3, H4]**

**Native use:** separate events from inferred observations, maintain refreshable standing summaries, and make consolidation latency, cost and evidence loss visible.

### Mem0

Mem0 extracts durable facts from messages and retrieves them for an application to select into its prompt. The documented automatic extraction path is additive, with deduplication and entity extraction; explicit update/delete remain available. Retrieval combines semantic, keyword and entity signals, with user/agent/run/metadata scoping. Extracted memories are not a verbatim transcript by default. **[M1]**

The current OSS migration guide removes the earlier external graph-store integration. Entity-aware OSS retrieval must not be advertised as the previous graph feature. Current Platform Graph Memory links entities and memories for ranking; it is not a typed predicate graph. Interactive visualization has plan restrictions. **[M2, M3]**

Platform Dream adds lifecycle processing beyond ADD-only extraction. Scheduled synthesis is opt-in on Pro+ and has eligibility limits. Expiration hides memory from search/list but does not erase it; direct ID retrieval can still expose an expired record. **[M4, M5]**

**Native use:** distinguish extraction from lifecycle maintenance, preserve superseded evidence, and define active-only/history/deleted query behavior explicitly.

### Zep and Graphiti

Graphiti provides self-operated temporal graph extraction and hybrid retrieval. Zep adds managed users, threads, context assembly, observations, developer tooling and governance; deploying Graphiti does not reproduce those surrounding services. **[Z1]**

The temporal model distinguishes when a fact applied from when the system learned it. Historical facts can be invalidated without being erased. **[Z2]**

Zep v4 Agent Skills compiles verified execution traces into versioned procedures with applicability, preconditions, outcomes, stop/recovery behavior and supporting runs. It serves procedures to another runtime and does not execute the agent's code. At this snapshot, Agent Skills is available to Cloud accounts but not BYOK or BYOC deployments. **[Z3]**

Policy-based context access is an Enterprise capability distinct from dashboard RBAC. Retention and deletion have separate derived-object and backup consequences. **[Z4, Z5]**

**Native use:** retain valid-time and recording-time history, enforce authorization through graph traversal, and admit learned procedures only through versioned native policy and verified outcomes.

### Letta

Letta describes a persistent agent containing identity, tools/model configuration, conversations and memory. This is a broader runtime surface than a memory-only service. **[L1]**

Current MemFS uses an agent-owned Git repository with Markdown files. Root memory enters the prompt; indexed deeper directories remain available for selective reading. MemFS has no semantic/vector index by default: optional search components add that behavior. Cloud message search and local transcript search have different capabilities; cloud-hosted sharing is a separate feature. **[L2]**

Dreaming uses background agents to consolidate useful lessons. A second agent can review proposed changes, but that option does not constitute human approval. Memory inspection includes files, history and diffs. **[L3]**

The official site places the older always-visible core blocks and on-demand semantic archive under **V1 SDK (legacy)**. Their documented behavior should not be silently attributed to the current MemFS default. **[L4, L5]**

**Native use:** support bounded active memory, selective deep retrieval, reviewable edits and background consolidation while keeping execution identity and authority in native controls.

### Cognee

Current documentation separates permanent ingestion from fast session memory, with optional background promotion to a graph. Recall identifies result sources and exposes incomplete/failed indexing states. Improve bridges sessions, distils lessons, applies feedback and reviews conflicting facts with per-stage outcomes. **[C1-C3]**

Memify is deprecated; its former default embedding work was removed, so a call without custom tasks now does no enrichment. Current plans should use the documented remember/recall/improve/forget contracts. **[C4]**

Temporal retrieval uses extracted date nodes and time windows, with hybrid fallback when no usable window is available. Forgetting removes relevant memory and cache state, while physical source bytes and retained history require explicit treatment. COGX provides typed exchange records and documented preservation/rederivation modes, with provenance coverage limits. **[C5-C7]**

**Native use:** expose each ingestion/consolidation stage, preserve disputes, and make portable interchange describe what it preserves or loses. Reuse existing storage; a new engine requires measured need rather than feature matching by database brand.

### GBrain

The reference is **garrytan/gbrain**, not another project with a similar name. It offers shared cited memory over Markdown through MCP/CLI. Keyless operation provides keyword retrieval and typed graph support; semantic features and synthesis depend on configured providers/agents. The project identifies frequent 0.x releases and an experimental optional Rust engine. **[G1]**

Its boundaries explicitly preserve harness ownership of identity, configuration and permissions. A saved page and a reconciled graph are separate outcomes. Forget withdraws active recall; physical purge is separate. Markdown export omits database-only and operational state and is not a full backup. **[G2]**

The memory-verb protocol includes recall, remember, entity, synthesize, forget, context_pack and delta, with scope, budget and error contracts. **[G3]**

The documentation index describes dream-pattern processing and budgeted maintenance. Some linked detail pages were unavailable during this review; an exact complete dream-phase count is therefore not asserted. The repository's own evaluations include limitations and cases where simpler methods win. **[G4, G5]**

**Native use:** provide stable memory operations, honest partial-state receipts, inspectable evidence and portable knowledge without treating recalled content as execution authority.

## Phase legend

These identifiers refer to the native memory extension program, not replacements for M0-M9.

| Phase | Planning area |
| --- | --- |
| MEM-P00 | Contracts and baseline |
| MEM-P01 | Lifecycle, storage and authorization |
| MEM-P02 | Ingestion |
| MEM-P03 | Hybrid recall |
| MEM-P04 | Temporal graph |
| MEM-P05 | Bounded reasoning |
| MEM-P06 | Active memory and context assembly |
| MEM-P07 | CAG and caching |
| MEM-P08 | Consolidation and procedural learning |
| MEM-P09 | Team memory and scopes |
| MEM-P10 | Interoperability |
| MEM-P11 | Memory Studio |
| MEM-P12 | Operations |
| MEM-P13 | Integrated rollout |

## Native capability inventory

**Every row below is Proposed.** The requirements are Agentic Company design targets, not vendor feature-parity assertions. Reference codes indicate inspiration only. They are not acceptance evidence, implementation dependencies or a commitment to install the referenced product.

| ID | Feature family and proposed native requirement | Phase(s) | Reference inspiration | State |
| --- | --- | --- | --- | --- |
| MCF-01 | **Canonical contracts.** Define typed episodes, facts, preferences, decisions, entities, observations, profiles and procedures, with stable IDs, explicit schema versions and documented read/write/lifecycle semantics. Keep planning targets separate from canonical acceptance counters. | MEM-P00, MEM-P01 | H1, M1, Z3, C7 | Proposed |
| MCF-02 | **Exact provenance.** Bind each item to source identity, revision/hash, authorized source span, actor, transformation/model version and run. Track dependencies of summaries, graph edges and procedures so corrections or revocation invalidate descendants. | MEM-P00, MEM-P01, MEM-P02 | H2, Z3, C7, G3 | Proposed |
| MCF-03 | **Authorization and trust.** Apply existing workspace/project/user/agent authority at capture, indexing, retrieval, traversal, context assembly and publication. Preserve trust labels for external text; memory never expands tool permissions or overrides instruction hierarchy. | MEM-P01, MEM-P09 | Z4, G2 | Proposed |
| MCF-04 | **Revision-safe writes.** Provide idempotent ingestion, exact replay, optimistic concurrency, conflict receipts and durable change history. A retried job must not create duplicate claims or accidentally resurrect withdrawn material. | MEM-P01, MEM-P12 | G2, G3; native lifecycle requirements | Proposed |
| MCF-05 | **Complete lifecycle.** Define candidate, active, disputed, superseded, merged, expired, withdrawn and erased states. Separate hide-from-recall from physical erasure; propagate lifecycle changes through indexes, derived knowledge, cached contexts and recovery paths. | MEM-P01, MEM-P07, MEM-P12 | M4, M5, C6, G2 | Proposed |
| MCF-06 | **Native durable storage.** Keep authoritative records in the approved native persistence model. Treat lexical/vector/graph structures as governed projections with rebuild status and versioned migrations. Introduce another engine only after measured constraints justify it. | MEM-P01, MEM-P12 | C1, G1; native architecture requirement | Proposed |
| MCF-07 | **Explicit and automatic capture.** Support remember/correct/forget intents and policy-controlled capture from conversations, Tasks, Runs, Decisions and reviewed documents. Preserve speaker attribution and audience; expose opt-outs and prevent secrets or incidental tool output from being silently promoted. | MEM-P02, MEM-P09 | M1, L3, G2 | Proposed |
| MCF-08 | **Incremental connectors.** Define connector cursor, source identity, revision, deletion, permission-change and retry contracts. Stage imports before promotion; avoid broadening the source ACL when content moves into memory. External writes stay subject to existing action authorization. | MEM-P02, MEM-P10 | H1, C1, G4; native connector requirements | Proposed |
| MCF-09 | **Documents, code and multimodal evidence.** Plan text, structured data, code, document, image/OCR and audio/transcript ingestion behind explicit parsers. Preserve originals, source spans, extraction confidence and errors; a text summary must not substitute for the original evidence. | MEM-P02, MEM-P03 | C1; native ingestion requirement | Proposed |
| MCF-10 | **Multilingual and date fidelity.** Preserve original language, identifiers and quoted evidence; support Persian/English search and mixed-script names. Record timezone and date precision, distinguish translation from source text, and expose ambiguous relative dates. | MEM-P02, MEM-P03, MEM-P04 | H1, C5; native product requirement | Proposed |
| MCF-11 | **Hybrid retrieval and reranking.** Combine lexical/exact, vector, entity and metadata signals behind a query router. Keep keyless lexical retrieval usable; bound reranking cost, explain selected signals, and report unavailable indexes or degraded routes. | MEM-P03 | H1, M1, C2, G3 | Proposed |
| MCF-12 | **Evidence delivery.** Return authorized passages, sections or pages with citations, revision identifiers, freshness, score components and explicit gaps. Pack within a declared token budget; no result, partial result and access denial must have distinct behavior. | MEM-P03, MEM-P05, MEM-P06 | C2, G3 | Proposed |
| MCF-13 | **Entity and relation quality.** Support typed entities, aliases, conservative deduplication, merge/split history, relation schemas and ontology mappings. Preserve direct, extracted and inferred edge types; a plausible entity match must not silently merge different people or projects. | MEM-P04 | Z1, C3, G1 | Proposed |
| MCF-14 | **Temporal history.** Model world-valid intervals and recording history separately, retain supersession evidence and support as-of queries. Keep unknown dates and imprecise dates explicit; verify that historical reads use authorized evidence rather than current facts projected backward. | MEM-P04 | Z2, C5, G3 | Proposed |
| MCF-15 | **Bounded graph reasoning.** Plan multi-hop traversal, query decomposition, typed constraint/rule evaluation and evidence-supported conclusions with hop, time and spend limits. Label deductions and unresolved conflicts. A general KAG claim requires its own defined solver contract and acceptance evidence. | MEM-P04, MEM-P05 | Z1, C2, G1; native reasoning requirement | Proposed |
| MCF-16 | **Active/core memory.** Provide size-bounded identity-independent working context: approved preferences, stable project facts and selected procedures. Make pinning, eviction, source revision and inclusion reasons visible. Active content remains subject to current authority and trust boundaries. | MEM-P06 | L2, L4 | Proposed |
| MCF-17 | **Session and Task continuity.** Separate conversation history, temporary working notes, memory snapshots and authoritative Task/Run checkpoints. Bind selected memory to the execution contract and recheck access on continuation; memory storage must not imply unsupported native resume behavior. | MEM-P06 | L1, C1, G2; native execution requirement | Proposed |
| MCF-18 | **Context assembly and compaction.** Select active, episodic, semantic and procedural material under one budget. Record omissions and summaries with lineage; refresh stale summaries and allow source expansion. Prefetching must respect the same scope and spend limits as explicit recall. | MEM-P06, MEM-P08 | H1, L2, C2 | Proposed |
| MCF-19 | **CAG/provider cache contract.** Define optional reuse of stable prepared context through supported provider caching. Key by model/provider, exact ordered content, source revisions, tool/prompt versions and authorization context. Specify expiry, revocation invalidation, uncached fallback and measurable benefit. | MEM-P07 | Native target; not inferred from reference memory claims | Proposed |
| MCF-20 | **Other caches.** Keep retrieval-result, embedding, summary and answer caches distinct from CAG. Define correctness keys, freshness, scope isolation and dependency invalidation for each; a cached answer cannot bypass current permissions or stale-source checks. | MEM-P07, MEM-P12 | C2, C6; native cache requirement | Proposed |
| MCF-21 | **Consolidation and reflection.** Run bounded background jobs for deduplication, salience/decay, conflict detection, episode-to-fact promotion and standing summaries. Track proposed versus applied changes, evidence thresholds, model cost, retries, skips and review mode. Preserve contradictory source records. | MEM-P08 | H2, M4, L3, C3, G4 | Proposed |
| MCF-22 | **Profiles and living knowledge.** Build structured user/project profiles, observations and standing-question documents from authorized evidence. Expose field provenance, last refresh and stale/conflicted status; changing a source or audience invalidates the dependent view. | MEM-P08, MEM-P11 | H1, H2, C3 | Proposed |
| MCF-23 | **Procedural learning.** Derive candidate lessons and procedures from verified task outcomes, with preconditions, applicability, stop/recovery behavior and source runs. Version, review, admit, evaluate and roll back procedures through native policy; memory does not autonomously change tools or execution code. | MEM-P08, MEM-P13 | Z3, L2, C3 | Proposed |
| MCF-24 | **Shared and private memory.** Define user, agent, project, team and workspace scopes, explicit sharing and promotion rules, ownership transfer and conflict handling. A summary combining private sources must not become public through consolidation. | MEM-P01, MEM-P09 | H2, Z4, G2 | Proposed |
| MCF-25 | **Audience-aware collaboration.** Evaluate both the requesting principal and the audience receiving a response. Reauthorize handoffs and cross-agent context; preserve source grants and revocation across shared threads, summaries and delegated work. | MEM-P09, MEM-P10 | G2; native disclosure requirement | Proposed |
| MCF-26 | **Stable API, SDK and MCP surface.** Define remember/recall/correct/reflect/forget/context operations with versioned schemas, structured errors, receipts, budgets and pagination. Enforce least-privilege tool exposure and publish per-adapter capability/version manifests. | MEM-P10 | H1, G3 | Proposed |
| MCF-27 | **Import, export and Git portability.** Offer reviewable Markdown plus typed JSONL/manifests that preserve scope, evidence, temporal fields and lifecycle state. Report unmapped fields and loss. Keep portable export, full backup and source Git history as separate products. | MEM-P10, MEM-P12 | L2, C7, G2 | Proposed |
| MCF-28 | **Memory Studio.** Provide search, timeline/graph/detail views, source preview, inclusion explanations, diff/history, review queues, pin/correct/share/withdraw actions and deletion receipts. Show current capabilities and unfinished indexing without presenting proposals as accepted facts. | MEM-P11 | L3, Z1, G2 | Proposed |
| MCF-29 | **Observability and feedback.** Record traceable ingestion, retrieval, consolidation and invalidation events; expose latency, tokens, cost, index lag, evidence coverage and conflicts. Keep logs scoped and redact sensitive content. Feedback changes ranking/proposals under policy, not source truth. | MEM-P12 | H3, C3, G2 | Proposed |
| MCF-30 | **Evaluation and acceptance.** Assign Codex held-out project cases for recall, citation correctness, temporal change, contradictions, abstention, permission revocation, poisoning, deletion, concurrency and task usefulness. Compare against lexical/no-memory baselines with pinned configurations and separate failed/skipped/blocked results. | MEM-P12, MEM-P13 | H3, Z3, G5; native acceptance requirement | Proposed |
| MCF-31 | **Resource limits and recovery.** Apply native quotas to storage, ingestion, embeddings, retrieval and maintenance; expose reservation/settlement and degraded-mode behavior. Plan cancellation, restart, retry, migration, index rebuild, backup/restore and erase-tombstone replay without resurrecting revoked material. | MEM-P12 | G2, G4; native operations requirement | Proposed |
| MCF-32 | **Integrated adoption and rollout.** Integrate memory into native Assistant, Work, Agent and Operations flows through capability flags and evidence-backed promotion. Validate upgrade/rollback and adapter boundaries. A release decision depends on Codex evidence for the actual native source revision. | MEM-P13 | Native integration requirement | Proposed |

## Design decisions implied by this inventory

### Native authority remains canonical

Memory can propose facts, context and procedures. The current native authorization, Mission/Task contract, tool allowance, budget and execution state determine whether an action is permitted. A stored decision is evidence of a past decision, not a permanent authorization grant. Importing a vendor memory or skill cannot override those controls.

### A feature union does not require a vendor union

The target is one coherent native memory system. Begin with existing persistence and native services, then add replaceable projections and provider adapters. Do not install six products or introduce separate graph/vector/cache engines merely because the reference products use them. A backend change needs a measured limitation, migration/recovery design and a focused architecture decision.

### Quality, cost and confidentiality are joint constraints

The best retrieval route depends on the question and authorized evidence. Exact identifiers may favor lexical search; related concepts may favor embeddings; relationships and time may justify graph work. Richer retrieval or reflection can increase latency, spend and the amount of sensitive context handled. Routing must expose these tradeoffs rather than promising that every query uses every mechanism.

### Derived material remains revocable

Summaries, embeddings, entity links, context packs, profiles, procedures and caches inherit dependencies from their evidence. Source deletion, correction or permission change must trigger a defined refresh, exclusion or removal path. A system that removes the original passage while continuing to expose its derived summary has not completed that lifecycle operation.

### Procedural memory does not self-authorize execution

Learned procedures require verified outcomes, applicability, source runs, a candidate version and admission policy. Agent review, human approval and Codex validation are different evidence types. The runtime still checks current tools, environments, budgets and stop conditions when a procedure is selected.

## Research and validation boundaries

- No comparative performance number in vendor material becomes an Agentic Company acceptance target without a defined dataset, source revision, reader model, judge, prompt, cost and metric.
- Published evaluations may use different readers, context budgets, exclusions or grading rules. They cannot establish a universal most-complete or most-accurate product ranking.
- A documentation mention establishes a documented interface or claim. It does not verify reliability, tenant isolation, physical erasure or recovery in our deployment.
- The CAG target and bounded rule/constraint reasoning targets are our own explicit design requirements. They are not inferred from the presence of profiles, summaries or a graph in a reference product.
- Runtime demonstrations, new tests, builds, deployment/recovery exercises and acceptance execution are assigned to Codex for the implementation stages. This planning document supplies no new passing evidence.
- Before implementation, recheck reference features that depend on paid plans, beta access, local/cloud mode or a moving release branch. Preserve these research caveats when creating adapter tickets.

## Primary source register

All entries were reviewed for this planning snapshot on **2026-12-07**. The links are official documentation or repositories. Documentation paths carrying a version identify the documentation surface, not necessarily an installed package version. Most other URLs are mutable and must be pinned or rechecked for implementation work.

| ID | Primary source | Supports / version caveat |
| --- | --- | --- |
| H1 | [Hindsight repository](https://github.com/hindsightai/hindsight) | Operations, memory vocabulary, retrieval and integration/self-hosting overview; moving repository |
| H2 | [Hindsight observations](https://hindsight.ai/oss/1.2/developer/observations) | Consolidation, evidence dependencies and tag scope; OSS 1.2 documentation |
| H3 | [Hindsight monitoring](https://hindsight.ai/oss/1.2/developer/monitoring) | Metrics and tracing; OSS 1.2 documentation |
| H4 | [Hindsight Memory Defense](https://hindsight.ai/oss/1.2/developer/memory-defense) | Optional forward-ingestion redact/block scope; OSS 1.2 documentation |
| M1 | [How Mem0 works](https://docs.mem0.ai/core-concepts/how-it-works) | Extraction versus retrieval and current additive behavior |
| M2 | [Mem0 OSS migration](https://github.com/mem0ai/mem0/blob/main/docs/migration/oss-v2-to-v3.mdx) | New algorithm and removal of former graph-store integration; moving main branch |
| M3 | [Mem0 Platform Graph Memory](https://docs.mem0.ai/platform/features/graph-memory) | Current Platform entity connections and visualization availability |
| M4 | [Mem0 Dream](https://docs.mem0.ai/platform/features/dream) | Platform lifecycle and opt-in synthesis eligibility |
| M5 | [Mem0 expiration](https://docs.mem0.ai/platform/features/memory-expiration) | Expiry semantics and distinction from erasure |
| Z1 | [Zep versus Graphiti](https://help.getzep.com/v4/zep-vs-graphiti) | OSS framework versus managed product; v4 documentation |
| Z2 | [Zep temporal knowledge graphs](https://www.getzep.com/ai-agents/temporal-knowledge-graph/) | Valid-time and recording-time explanation |
| Z3 | [Zep Agent Skills](https://help.getzep.com/v4/agent-skills) | Procedural learning, evidence, runtime boundary and deployment availability; v4 |
| Z4 | [Zep policy-based access control](https://help.getzep.com/v4/policy-based-access-control) | Enterprise context authorization versus dashboard roles; v4 |
| Z5 | [Zep context retention](https://help.getzep.com/v4/context-retention) | Deletion, derived data and retention boundaries; v4 |
| L1 | [Letta stateful agents](https://docs.letta.com/concepts/stateful-agents) | Persistent agent identity and local/cloud distinction |
| L2 | [Letta MemFS](https://docs.letta.com/concepts/memfs) | Current Git memory, context hierarchy, optional search and sharing |
| L3 | [Letta memory and dreaming](https://docs.letta.com/configuration/memory) | Editing, inspection, consolidation and review behavior |
| L4 | [Letta memory blocks](https://docs.letta.com/v1-sdk/memory/memory-blocks) | Core blocks; explicitly legacy V1 SDK surface |
| L5 | [Letta archival memory](https://docs.letta.com/v1-sdk/memory/archival-memory) | On-demand semantic archive; explicitly legacy V1 SDK surface |
| C1 | [Cognee remember](https://docs.cognee.ai/core-concepts/main-operations/remember.md) | Permanent/session ingestion, ownership, indexing and backend constraints |
| C2 | [Cognee recall](https://docs.cognee.ai/core-concepts/main-operations/recall.md) | Routing, source-tagged results and partial/failed memory behavior |
| C3 | [Cognee improve](https://docs.cognee.ai/core-concepts/main-operations/improve.md) | Consolidation, conflict review and stage outcomes |
| C4 | [Cognee legacy Memify](https://docs.cognee.ai/core-concepts/main-operations/legacy-operations/memify.md) | Deprecation and removed default work |
| C5 | [Cognee temporal knowledge graph](https://docs.cognee.ai/guides/temporal-knowledge-graph) | Date precision, window retrieval and fallback limitations |
| C6 | [Cognee forget](https://docs.cognee.ai/core-concepts/main-operations/forget.md) | Memory/cache removal and surviving stored bytes/history |
| C7 | [Cognee COGX](https://docs.cognee.ai/core-concepts/further-concepts/cogx.md) | Typed interchange, provenance coverage and import modes; described format 0.2 |
| G1 | [GBrain repository](https://github.com/garrytan/gbrain) | Project identity, keyless baseline, optional providers and 0.x status |
| G2 | [GBrain memory boundaries](https://github.com/garrytan/gbrain/blob/master/docs/guides/memory-boundaries.md) | Harness authority, graph reconciliation, forgetting/purge and backup limits |
| G3 | [GBrain memory verbs](https://github.com/garrytan/gbrain/blob/master/docs/protocol/MEMORY_VERBS_v1.md) | Versioned MCP operation contracts and response metadata; protocol v1 |
| G4 | [GBrain documentation index](https://github.com/garrytan/gbrain/blob/master/llms.txt) | Documented dream/maintenance and integration topics; detail-page access was incomplete |
| G5 | [GBrain evaluation discussion](https://github.com/garrytan/gbrain#where-gbrain-still-loses) | Published limitations; not an independent benchmark or native acceptance result |

