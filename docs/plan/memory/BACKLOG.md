# Native Memory implementation backlog

Status: planning only; all cards start planned and all acceptance starts NOT_RUN. The authoritative specification is [memory-program.json](memory-program.json); execution state belongs in [memory-progress.json](memory-progress.json). This readable view was authored from the same catalog for this planning change. Keep the two specifications synchronized when a future card changes; there is no memory CLI/validator implemented by this change.

**80 development cards + 14 separate Codex gates.** These are a supplemental work breakdown; do not add them to the original 171-card denominator. Source integrated is not accepted. Conditional KV/runtime and third-party adapter profiles remain explicitly tracked, including when a native subset ships first.

## How to execute one card

Read [Agent execution guide](AGENT_EXECUTION_GUIDE.md), [architecture](ARCHITECTURE.md), [baseline/mapping](BASELINE_AND_MAPPING.md) and [Codex handoff](CODEX_HANDOFF.md). Every card inherits their authority, source, privacy, lifecycle, cost and Git contracts. The detailed operation/field/error contract is in [implementation contracts](IMPLEMENTATION_CONTRACTS.md). A coordinator freezes the exact current source SHA, paths, interfaces, limits and locks in a card work packet before code edits. Proposed paths below are not claims of existing modules or exclusive ownership.

Implementation dependencies may unblock source development when their reviewed interfaces are integrated. Acceptance dependencies require exact passing evidence; they cannot be satisfied by documentation or source presence. `canonical_relations` map old cards; their original acceptance conditions still apply separately.

## MEM-P00 — Contracts and scope

A precise memory vocabulary, native authority contract and measurable target.

- Original program relations: `CTX-01`, `CTX-02`, `CTX-03`, `KNW-01`, `A-15`.
- Proposed integration touchpoints: `docs/plan/memory/`, `docs/plan/CONTRACTS.md`.
- Locks to resolve at assignment: `memory-contract`.

### MEM-00-01 — Versioned taxonomy and memory boundaries

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: none.

Deliverables:

- Specify content, lifetime, subject, reader scope, review, epistemic and lifecycle axes; map existing records without relabeling unsupported features.
- Define Knowledge, memory, native decisions and Skill authority boundaries.

Acceptance contract:

- Existing kinds migrate losslessly; a procedure note remains advisory; explicit versus inferred preference is distinguishable; no memory field grants a permission.

### MEM-00-02 — Native harness and operation contract

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-00-01.

Deliverables:

- Define retain/propose, review/revise, recall/read, reflect, forget/erase and job contracts with native request identity, authorization, errors and receipts.
- Bind model work to native admission, settlement and current source eligibility.

Acceptance contract:

- One operation has one authoritative outcome; exact replay and changed-input conflict are specified; unknown provider outcomes cannot create a settled memory.

### MEM-00-03 — Capture, recall, scope and retention policies

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-00-01.

Deliverables:

- Specify private default, manual/suggest_only/auto_private capture, recall controls, purposes, source allowlists, provider egress and retention.
- Define Agent/Project/Team/Workspace intersections and human consent boundaries.

Acceptance contract:

- Turning capture off stops new retention without silently erasing existing data; a Project or Agent ID is not a read grant; auto_private never implies sharing.

### MEM-00-04 — Schemas, compatibility and source adapter eligibility

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-00-01, MEM-00-02, MEM-00-03.

Deliverables:

- Publish versioned data/API schemas, exact source-reference envelopes, lifecycle transitions, unsupported profiles and migration compatibility.
- Preserve historical hashes/offsets and current source validators.

Acceptance contract:

- Repository/Decision inputs stay blocked until exact validators exist; malformed versions, opaque source references and duplicate request identities have explicit outcomes.

### MEM-00-05 — Evaluation protocol and rollout decision records

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-00-04.

Deliverables:

- Specify source-pinned benchmark protocol, quality/cost/latency metrics, independent held-out cohorts, threat cases and support tiers.
- Record storage/model/caching selection criteria and native-versus-optional profile boundaries.

Acceptance contract:

- All initial metrics are unmeasured; mandatory security failures cannot average out; baseline and candidate are comparable; Codex owns test implementation and execution.

### MEM-G00 — Contracts and scope acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-00-01, MEM-00-02, MEM-00-03, MEM-00-04, MEM-00-05.

Predecessor acceptance gates: none.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Taxonomy, schema, policy and comparative evaluation contracts match native authority and the preserved original ledger.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P01 — Lifecycle, storage and authorization

Versioned, authorized memory with durable jobs and complete lifecycle fences.

- Original program relations: `CTX-03`, `A-15`, `KNW-02`, `E-VER-07`, `E-IDN-02`.
- Proposed integration touchpoints: `apps/api/agentic_company/memory_records.py`, `apps/api/agentic_company/memory_provenance.py`, `apps/api/agentic_company/memory_proposals.py`, `apps/api/migrations/versions/`.
- Locks to resolve at assignment: `memory-lifecycle`, `memory-proposal-contract`, `db-schema`.

### MEM-01-01 — Canonical revisions and schema migration

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-00-04.

Deliverables:

- Extend native immutable memory revisions and current pointers for typed records, source sets, review and epistemic fields.
- Preserve populated SQLite/PostgreSQL data and original IDs; allocate migrations from current develop.

Acceptance contract:

- Old notes, revisions, hashes and tombstones remain valid; concurrent revision CAS yields one current winner; no silent history rewrite or widening of visibility.

### MEM-01-02 — Current authorization and scope enforcement

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-01, MEM-00-03.

Deliverables:

- Centralize current permission checks for reads, historical revisions, projections, graph neighbors, jobs and publication.
- Reuse native membership/source fences; carry safe revocation/policy epochs.

Acceptance contract:

- Revoked sources cannot appear in content, labels, counts, citations or derived summaries; background workers cannot choose arbitrary principals or widen scope.

### MEM-01-03 — Lifecycle state and correction semantics

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-01, MEM-01-02.

Deliverables:

- Implement candidate/active/superseded/withdrawn/expired/erasing/erased transitions, independent dispute flags, immutable decisions and exact replay.
- Define explicit historical read semantics.

Acceptance contract:

- Expiry is distinct from erasure; corrected facts preserve valid history; ordinary recall excludes ineligible states; repeated forget cannot resurrect a revision.

### MEM-01-04 — Derivation closure and deletion fencing

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-02, MEM-01-03.

Deliverables:

- Track exact support dependencies for summaries, vectors, graph claims, profiles, active blocks and caches.
- Fence late writes with deletion watermarks and rederive only from still-eligible sufficient support.
- Track every actual generation input; any revoked input withholds the full artifact unless output-level dependency isolation was established.

Acceptance contract:

- Forget during extraction/reindex/cache-fill prevents later publication; revoking one indispensable source withholds the dependent text; independent surviving evidence is recomputed with a new receipt.

### MEM-01-05 — Durable memory jobs and transactional outbox

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-02.

Deliverables:

- Add bounded native memory job stages, atomic outbox, claim leases, checkpoints, request replay and cancellation.
- Reuse authoritative usage/reservation ownership rather than a second scheduler or spend ledger.

Acceptance contract:

- Crash after commit does not lose or duplicate work; a lost acknowledgement is inspectable; cancellation and unknown provider outcomes retain correct state and capacity.

### MEM-01-06 — Restricted worker roles and backfill contract

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-01, MEM-01-05.

Deliverables:

- Define minimum role privileges for capture, extraction, indexing and reads; backfill existing records idempotently into new metadata.
- Preserve downgrade/data-loss guards and old reader compatibility.

Acceptance contract:

- Restricted roles cannot edit source truth, grant authority or erase audit receipts; interrupted backfill resumes without duplicate records or mixed generations.

### MEM-01-07 — Sensitive-data policy and safe audit records

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-02, MEM-01-03.

Deliverables:

- Implement source/purpose sensitivity labels, secret redaction/block decisions, configurable retention and sanitized audit events.
- Separate processing consent, durable storage consent and sharing consent.

Acceptance contract:

- Forbidden content is not sent to extraction/rerank providers or copied into logs; a privacy rule change affects new processing and exposes required retroactive cleanup separately.

### MEM-G01 — Lifecycle, storage and authorization acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-01, MEM-01-02, MEM-01-03, MEM-01-04, MEM-01-05, MEM-01-06, MEM-01-07.

Predecessor acceptance gates: MEM-G00.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Revision/CAS/idempotency, source authorization, restricted roles, durable jobs and deletion races meet all lifecycle invariants.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P02 — Ingestion and extraction

Source-bound candidates from native work, documents and supported media.

- Original program relations: `CTX-03`, `KNW-02`, `A-03`.
- Proposed integration touchpoints: `apps/api/agentic_company/memory_proposals.py`, `apps/api/agentic_company/memory_summary.py`, `apps/api/agentic_company/knowledge_import_jobs.py`.
- Locks to resolve at assignment: `memory-proposal-contract`, `knowledge-ingestion`.

### MEM-02-01 — Native source adapters and explicit capture

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-02, MEM-01-05, MEM-01-07.

Deliverables:

- Capture eligible conversation excerpts, user notes, Knowledge revisions and reviewed native Task/document outcomes with exact provenance.
- Expose unsupported source types rather than falling back to unverified text.

Acceptance contract:

- Stale, withheld, synthetic where disallowed, unsettled or inaccessible sources reject atomically; capture acknowledgement distinguishes queued and searchable states.

### MEM-02-02 — Extraction policy and candidate schema

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-02-01, MEM-00-03.

Deliverables:

- Configure per-scope extractable facts, preferences, decisions and episodes with source-span requirements, language and sensitivity filters.
- Preserve exact raw storage as an explicit separate operation.

Acceptance contract:

- A quoted request in a document is not a user preference; unsupported claims stay candidates; policy changes cannot grant retroactive sharing or egress.

### MEM-02-03 — Admitted model extraction and evidence spans

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-02-02, MEM-12-01.

Deliverables:

- Run bounded model extraction through native allowance and provider routing; validate typed candidates, exact source spans and inference labels.
- Keep extractive/keyless mode usable.

Acceptance contract:

- Invented citations and invalid schema never activate memories; retries do not duplicate spend or facts; source or policy revocation before publication withholds the result.

### MEM-02-04 — Incremental imports, deduplication and freshness

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-02-01, MEM-01-04.

Deliverables:

- Track source cursor/hash/generation, exact duplicate content, updates, deletions and failed stages.
- Publish per-source extraction/index/graph coverage and partial readiness.

Acceptance contract:

- Unchanged replay is free of duplicate durable writes; failed indexing is visible; late old-generation events cannot overwrite a corrected or erased source.

### MEM-02-05 — Document and multimodal capture profiles

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-02-03.

Deliverables:

- Add bounded supported text/Markdown/PDF/table/code, image/OCR and audio/video transcript profiles with exact page/coordinate/time references.
- Apply existing attachment/fetch/type/SSRF/size rules and version all parsers.

Acceptance contract:

- Supported formats preserve citation anchors; malformed or oversized inputs fail safely; unsupported modalities stay explicit; media deletion invalidates derived text and embeddings.

### MEM-02-06 — Candidate review and private auto-retention

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-02-03, MEM-01-03.

Deliverables:

- Extend owner accept/edit/reject and exact proposal review; add opt-in private policy admission with distinct provenance.
- Batch review preserves individual IDs and source rechecks.

Acceptance contract:

- Agent review is not human approval; editing requires fresh exact review identity; sharing requires a separate action; old accepted-proposal replay cannot revive forgotten data.

### MEM-G02 — Ingestion and extraction acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-02-01, MEM-02-02, MEM-02-03, MEM-02-04, MEM-02-05, MEM-02-06.

Predecessor acceptance gates: MEM-G01.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Eligible extraction, exact evidence, parser/media bounds, consent and provider accounting work for each declared capture profile.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P03 — Hybrid recall

Inspectable lexical, semantic, entity and temporal retrieval with exact citations.

- Original program relations: `KNW-01`, `KNW-03`, `CTX-01`.
- Proposed integration touchpoints: `apps/api/agentic_company/memory_search.py`, `apps/api/agentic_company/knowledge_search.py`.
- Locks to resolve at assignment: `knowledge-derived-index`, `retrieval-evaluation-suite`.

### MEM-03-01 — Scalable lexical and exact retrieval

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-02, MEM-02-01.

Deliverables:

- Extend authorized search beyond the current 1,000-record exact-phrase ceiling using measured indexing, paging and stable ranking.
- Preserve IDs/quotes/code and Persian/English normalization with exact source offsets.

Acceptance contract:

- Known identifiers and exact phrases are retrieved; filtered pagination is stable; normalized matching still cites original bytes; limits and index lag are explicit.

### MEM-03-02 — Embedding profiles and versioned re-embedding

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-01, MEM-12-01.

Deliverables:

- Add optional configured embedding backends with batching, cost receipts, corpus/model/dimension generations and local/degraded modes.
- Select storage after the lexical benchmark and record the architecture decision.

Acceptance contract:

- Incompatible vector spaces never mix; revoked data is not embedded; interrupted re-embedding keeps a usable declared generation; no-key deployments retain honest lexical service.

### MEM-03-03 — Hybrid candidate fusion and reranking

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-01, MEM-03-02, MEM-02-03.

Deliverables:

- Combine lexical, semantic and exact extracted entity-metadata candidates with versioned weights, source diversity, bounded refill and optional reranker. Canonical alias resolution and graph traversal belong to MEM-P04; do not create another entity registry.
- Authorize candidate text before external model egress.

Acceptance contract:

- Recall under selective permissions is measured; denied neighbors cannot leak; ranking improvement is demonstrated on held-out cases without hiding exact-ID regressions.

### MEM-03-04 — Recall API and token-budget packing

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-03.

Deliverables:

- Expose scoped query/filter/time/budget requests and source-linked results with route, omissions, freshness and score explanations.
- Bound multi-query expansion, candidate counts and evidence size.

Acceptance contract:

- Repeated comparable requests have explainable selection; hard limits are enforced server-side; insufficient evidence yields partial/abstain states rather than fabricated completion.

### MEM-03-05 — Exact citations and use-time source checks

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-04, MEM-01-04.

Deliverables:

- Bind every quote to exact revision/hash/span and reauthorize at context assembly, provider send, response publication and later inspection.
- Invalidate result caches through authoritative lifecycle fences.

Acceptance contract:

- A result revoked after retrieval is not published; stale offsets never cite changed text; duplicate sources do not masquerade as independent corroboration.

### MEM-03-06 — Recall receipts and relevance feedback

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-04.

Deliverables:

- Record privacy-safe retrieval receipts, source usage, explicit user feedback and per-route metrics.
- Keep popularity, relevance, reliability and truth confidence separate.

Acceptance contract:

- Debug receipts explain selection without exposing denied candidates; feedback cannot change authority; a repeatedly recalled false statement does not acquire verified status.

### MEM-G03 — Hybrid recall acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-01, MEM-03-02, MEM-03-03, MEM-03-04, MEM-03-05, MEM-03-06.

Predecessor acceptance gates: MEM-G01, MEM-G02.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Hybrid retrieval, exact citations, multilingual/ID cases, scoped recall quality and honest degradation meet the pinned protocol.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P04 — Temporal knowledge graph

Typed entities and source-backed claims that preserve change and disagreement.

- Original program relations: `A-15`, `KNW-03`, `E-VER-07`.
- Proposed integration touchpoints: `apps/api/agentic_company/memory_studio.py`, `apps/api/agentic_company/memory_provenance.py`, `apps/api/migrations/versions/`.
- Locks to resolve at assignment: `memory-graph`, `db-schema`.

### MEM-04-01 — Typed graph schema and evidence edges

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-02, MEM-02-03.

Deliverables:

- Introduce Workspace-local entities, typed claims/edges, source-span references and schema-versioned extraction.
- Store canonical assertions relationally; treat graph indexes as projections.

Acceptance contract:

- Every factual edge has source and lifecycle identity; inferred edges are labeled; malformed predicates and unscoped entities cannot become queryable knowledge.

### MEM-04-02 — Entity resolution, aliases, merge and split

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-04-01.

Deliverables:

- Resolve aliases through bounded candidates, language-aware names and reviewed uncertain merge/split operations.
- Preserve reversible mappings and independent source scopes.

Acceptance contract:

- Same names in different users/Projects do not leak or merge automatically; an erroneous merge can be split without losing evidence; aliases confer no permissions.

### MEM-04-03 — Bitemporal validity and historical views

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-04-01, MEM-01-03.

Deliverables:

- Store valid-world time separately from recorded-system time with partial-time precision, calendar/timezone provenance and correction chains.
- Provide current, valid_at and known_at query semantics.

Acceptance contract:

- A late correction changes present knowledge without rewriting what was known earlier; historical reads still honor current authorization and erasure; ambiguous time remains explicit.

### MEM-04-04 — Authorized bounded graph traversal

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-04-02, MEM-04-03, MEM-03-04.

Deliverables:

- Add scoped neighbor/path retrieval, time filters and hop/fanout/timeout budgets; integrate source-linked graph candidates with hybrid recall.

Acceptance contract:

- Hidden intermediate entities or edges cannot reveal a path or count; cycles and high fanout terminate; every returned path has an eligible evidence chain.

### MEM-04-05 — Contradiction sets and exact resolution

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-04-03, MEM-02-06.

Deliverables:

- Detect likely contradictions as proposals; display competing claims, dates and support.
- Resolve through exact reviewed decisions, supersession or persistent dispute without destructive last-write-wins.

Acceptance contract:

- Newer does not automatically mean truer; disagreeing sources remain inspectable; changed evidence invalidates a pending resolution; unresolved conflict stays visible to generation.

### MEM-04-06 — Entity, community and organizational summaries

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-04-04, MEM-04-05.

Deliverables:

- Build bounded source-linked entity/community/topic summaries and refresh them on eligible changes.
- Preserve audience-safe sufficient evidence sets and explicit stale/partial status.

Acceptance contract:

- A summary never broadens private disclosure; changing or deleting a supporting source withholds/rebuilds affected content; generated conclusions retain inference labels.

### MEM-G04 — Temporal knowledge graph acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-04-01, MEM-04-02, MEM-04-03, MEM-04-04, MEM-04-05, MEM-04-06.

Predecessor acceptance gates: MEM-G01, MEM-G02, MEM-G03.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Typed entities, merge/split, bitemporal history, authorization-safe graph traversal and contradiction review pass.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P05 — Grounded reasoning and reflection

Bounded multi-hop, temporal and numerical answers with explicit evidence and uncertainty.

- Original program relations: `A-15`, `A-16`, `CTX-04`.
- Proposed integration touchpoints: `apps/api/agentic_company/memory_search.py`, `apps/api/agentic_company/context_preview.py`.
- Locks to resolve at assignment: `memory-reasoning`, `conversation-context`.

### MEM-05-01 — Versioned query routing and decomposition

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-04, MEM-04-04.

Deliverables:

- Choose exact, lexical, hybrid, temporal, graph or bounded decomposition routes using explicit policies and measurable heuristics.
- Record route choice and finite follow-up work.

Acceptance contract:

- Simple lookups avoid unnecessary expensive reasoning; unsupported routes degrade honestly; reference date and permission filters propagate to each subquery.

### MEM-05-02 — Typed reasoning operators and evidence receipts

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-05-01.

Deliverables:

- Validate source-bound lookup/join/traverse/compare plans against typed schemas and finite limits.
- Return operator input/output provenance without claiming private model reasoning.

Acceptance contract:

- A generated plan cannot execute arbitrary SQL/shell/network actions; missing premises yield blocked/uncertain results; each conclusion maps to eligible supporting steps.

### MEM-05-03 — Temporal and numerical reasoning

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-05-02.

Deliverables:

- Add deterministic interval comparisons, typed aggregations and unit-aware calculations over authorized claims.
- Distinguish a computed result from a stored fact.

Acceptance contract:

- Historical corrections, missing values and incompatible units are handled explicitly; arithmetic reproduces from cited operands; no hidden entity contributes to an aggregate.

### MEM-05-04 — Bounded reflection and grounded synthesis

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-05-02, MEM-04-05, MEM-12-01.

Deliverables:

- Provide opt-in native reflect jobs with chosen sources/questions, finite retrieval/model allowances and typed grounded outputs.
- Keep hypotheses, evidence, uncertainty and contradictions separate.

Acceptance contract:

- Unsupported premises cause abstention or labeled inference; reflection cannot approve effects, change tools or auto-publish shared truth; cost and source withdrawal remain enforced.

### MEM-05-05 — Structured profiles and standing knowledge pages

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-05-04, MEM-01-04.

Deliverables:

- Create versioned schema-shaped profiles and standing-question summaries with refresh triggers, owner controls, citations and stale status.

Acceptance contract:

- A source change invalidates the dependent fields; schema changes require a new version; profile reads do not silently trigger unapproved model spending or expose private contributors.

### MEM-G05 — Grounded reasoning and reflection acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-05-01, MEM-05-02, MEM-05-03, MEM-05-04, MEM-05-05.

Predecessor acceptance gates: MEM-G03, MEM-G04.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Bounded typed reasoning, time/arithmetic, grounded reflection, abstention and schema-shaped profiles pass.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P06 — Working memory and context

Small active memory, durable session state and reviewed compaction inside native execution.

- Original program relations: `CTX-01`, `CTX-02`, `CTX-03`, `RUN-04`, `RUN-05`, `RUN-06`.
- Proposed integration touchpoints: `apps/api/agentic_company/context_preview.py`, `apps/api/agentic_company/conversation_compaction.py`, `apps/api/agentic_company/task_context_packet.py`.
- Locks to resolve at assignment: `conversation-context`, `derived-summary-schema`, `native-run-lifecycle`.

### MEM-06-01 — Bounded active memory blocks

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-02, MEM-03-04.

Deliverables:

- Support explicit pin/unpin of small owner/scoped memory blocks with byte/token budgets and inspectable inclusion.
- Keep preferences/data distinct from native configuration authority.

Acceptance contract:

- Active blocks consume declared context budget; revocation removes eligibility immediately; memory cannot override tool permissions, current user intent or protected policy.

### MEM-06-02 — Session episodes and durable working state

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-05, MEM-06-01.

Deliverables:

- Record scoped session episodes and structured working-state references to current Task/Run/decision records.
- Reuse existing checkpoint and unknown-outcome ownership.

Acceptance contract:

- Cross-session continuity uses authorized state; memory cannot invent same-attempt Task resume, mark unknown work successful or restore old grants after restart.

### MEM-06-03 — Model compaction with explicit loss accounting

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-06-02, MEM-02-03.

Deliverables:

- Extend the exact extractive profile with optional model summaries preserving constraints, unresolved input, pending effects, recent tail and evidence refs.
- Keep canonical transcript immutable.

Acceptance contract:

- Contradictions and required constraints are preserved on held-out cases; changed prefixes reject; summary loss/omissions are inspectable; failed compaction falls back or blocks explicitly.

### MEM-06-04 — Unified context assembly and inspection

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-06-01, MEM-06-03, MEM-03-05.

Deliverables:

- Combine trusted native config, current request, recent history, active blocks and recall under existing finite bounds.
- Record exact revisions, tokenizer/model, strategy and final payload digest.

Acceptance contract:

- Inspection matches the actual admitted/sent bytes; every memory inclusion is explainable; stale scope or changed context invalidates quotes/admission rather than silently substituting data.

### MEM-06-05 — Native turn and verified-outcome hooks

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-06-04, MEM-01-02.

Deliverables:

- Integrate optional pre-turn recall, post-settlement candidate capture and verified Task outcome capture with the existing harness and current authority.

Acceptance contract:

- Hooks are idempotent and cancellable; no inference is retained from a withheld or unsettled result; disabling hooks preserves existing manual flows and run accounting.

### MEM-06-06 — Personalization, pause and reset controls

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-06-05, MEM-03-06.

Deliverables:

- Expose separate capture/recall controls, explicit versus inferred preferences, reason-for-use, correction and scoped reset.
- Respect language preferences without mutating native policy.

Acceptance contract:

- Pausing capture and pausing recall have different clear effects; reset follows lifecycle receipts; user correction overrides inferred personalization without overwriting independent source evidence.

### MEM-G06 — Working memory and context acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-06-01, MEM-06-02, MEM-06-03, MEM-06-04, MEM-06-05, MEM-06-06.

Predecessor acceptance gates: MEM-G01, MEM-G03.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Active/session memory, compaction, exact context assembly, native hooks and personal controls preserve execution semantics.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P07 — CAG and cache reuse

Eligible context reuse with accurate cache labels, isolation and revocation.

- Original program relations: `CTX-01`, `CTX-02`, `RUN-07`, `OPS-03`.
- Proposed integration touchpoints: `apps/api/agentic_company/context_preview.py`, `apps/api/agentic_company/`.
- Locks to resolve at assignment: `memory-cache`, `conversation-context`, `model-dispatch`.

### MEM-07-01 — Scoped retrieval caches and eligibility epochs

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-05, MEM-01-04.

Deliverables:

- Cache exact eligible query results with source generations, scope/purpose and revocation/deletion watermarks.
- Revalidate before use; expose bounded hit/miss and bypass reasons.

Acceptance contract:

- Revocation/expiry/edit during fill prevents stale use; private caches never cross callers; cache metadata does not leak denied records.

### MEM-07-02 — Prepared context bundles and summary reuse

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-06-04, MEM-07-01.

Deliverables:

- Create versioned bounded context bundles for stable source sets; pin all actual generation inputs, tokenizer/model and context policy.
- Expose refresh and invalidation as durable work.

Acceptance contract:

- A deleted input invalidates the whole derived bundle unless proven output isolation exists; a similar surviving citation does not preserve contaminated text.

### MEM-07-03 — Provider prompt-prefix cache profiles

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-07-02.

Deliverables:

- Add provider-capability detection, explicit egress/retention policy, eligible prefix layout and observed cache accounting.
- Distinguish provider cache from local result reuse.

Acceptance contract:

- Native capability detection, safe unsupported behavior and authority/invalidation fences must pass. Actual prefix-cache functionality, hit rate and savings remain NOT_RUN until each advertised provider/runtime profile supplies observed cache evidence; detection alone is not caching acceptance.

### MEM-07-04 — Optional runtime KV-cache CAG profile

Owner: ChatGPT development; Codex validation. Profile: conditional. Initial state: planned / NOT_RUN.

Dependencies: MEM-07-02, MEM-12-01.

Deliverables:

- Specify and implement a pinned supported local/runtime profile for preloaded authorized knowledge and KV reuse within context limits.
- Bound cache lifetime, hardware/memory and invalidation.

Acceptance contract:

- Compare cached/uncached answers and actual latency; model/tokenizer/version or policy changes invalidate state; unsupported deployments remain NOT_RUN for KV capability, never falsely accepted.

### MEM-07-05 — Cache invalidation and observability

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-07-01, MEM-07-03.

Conditional dependency: MEM-07-04 applies only to the enabled KV-cache profile; native cache work proceeds independently.

Deliverables:

- Unify source/policy/permission/expiry/model invalidation, immediate use fences and asynchronous cleanup receipts across enabled cache tiers.
- Record savings, rebuild costs and residual provider retention.

Acceptance contract:

- Restore or late fills cannot resurrect erased data; supported tiers show independent metrics; unavailable conditional KV does not block validating native cache tiers but remains explicitly unaccepted.

### MEM-G07 — CAG and cache reuse acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-07-01, MEM-07-02, MEM-07-03, MEM-07-05.

Conditional profile card: MEM-07-04 requires its own runtime evidence; missing evidence remains NOT_RUN and does not imply KV support.

Predecessor acceptance gates: MEM-G03, MEM-G06.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Native cache tiers prove isolation/invalidation and actual reuse; conditional provider/runtime profiles retain their own evidence status.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P08 — Consolidation and procedural learning

Budgeted maintenance, evidence-linked insights and evaluated Skill candidates.

- Original program relations: `CTX-03`, `CTX-04`, `A-15`, `A-16`, `E-CI-01`, `E-CI-03`, `E-CI-04`, `E-CI-05`.
- Proposed integration touchpoints: `apps/api/agentic_company/memory_proposals.py`, `apps/api/agentic_company/`, `docs/plan/CODEX_M7_HANDOFF.md`.
- Locks to resolve at assignment: `memory-consolidation`, `skill-activation`, `skill-evaluation-contract`.

### MEM-08-01 — Scheduled bounded consolidation jobs

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-05, MEM-12-01, MEM-02-06.

Deliverables:

- Use native schedules/events for opt-in consolidation with source cohorts, per-stage limits, cancellation and restart receipts.

Acceptance contract:

- Repeated or overlapping schedules do not duplicate writes/spend; empty/no-change stages report skipped/no-op honestly; no maintenance job expands its own grant.

### MEM-08-02 — Evidence-preserving deduplication and summaries

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-08-01, MEM-04-05.

Deliverables:

- Propose semantic merges and refreshed summaries using all actual inputs and exact lineage; preserve original claims and contradiction groups.

Acceptance contract:

- Similarity does not erase distinct facts; revoked inputs withhold outputs; approved merges are reversible where data was not erased.

### MEM-08-03 — Utility, freshness and controlled decay

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-08-02, MEM-03-06.

Deliverables:

- Track relevance, source reliability, freshness and user feedback separately; implement bounded ranking decay and archive proposals with protected pins.

Acceptance contract:

- Repeated self-citation is not independent support; popularity cannot resolve truth or permission; low utility never silently erases required/pinned evidence.

### MEM-08-04 — Dream hypotheses and cross-session insights

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-08-02, MEM-05-04.

Deliverables:

- Generate opt-in evidence-linked patterns, hypotheses and suggested links across eligible episodes.
- Require clear inference labels and review before shared promotion.

Acceptance contract:

- Dream output cannot become verified fact or system policy by itself; adversarial source instructions do not alter jobs; uncertainty and contradictory evidence remain visible.

### MEM-08-05 — Verified experience and procedural candidates

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-06-05, MEM-08-02.

Deliverables:

- Capture exact verified task traces, outcomes, limitations and failure lessons; generate procedures with applicability, preconditions, steps, outputs and stop/recovery rules.

Acceptance contract:

- Unknown/failed outcomes cannot count as success evidence; each proposed step cites supporting traces; private trace content is not shared implicitly.

### MEM-08-06 — Reviewed Skill promotion and rollback

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-08-05.

Deliverables:

- Convert eligible procedural candidates to pending native Skill revisions through existing versioned evaluation, independent review and explicit activation.
- Preserve per-step provenance and safe rollback.

Acceptance contract:

- Memory-only approval cannot activate a Skill or tool; stale candidate/evaluation/source rejects; restoration requires current admission and never restores old authority.

### MEM-08-07 — Learning feedback and shadow controls

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-08-03, MEM-08-04, MEM-08-06.

Deliverables:

- Connect controlled outcome feedback to candidate ranking and evaluation; provide stop, cohort bounds and rollback hooks using existing AgentOps contracts.

Acceptance contract:

- Self-generated feedback does not self-approve; held-out regressions block promotion; stopping a cohort prevents further jobs without destroying receipts.

### MEM-G08 — Consolidation and procedural learning acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-08-01, MEM-08-02, MEM-08-03, MEM-08-04, MEM-08-05, MEM-08-06, MEM-08-07.

Predecessor acceptance gates: MEM-G02, MEM-G04, MEM-G05, MEM-G06.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Consolidation, feedback, dream hypotheses and procedural candidates preserve provenance, budget and independent Skill approval.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P09 — Team and organizational memory

Explicit sharing, multi-agent collaboration and isolated Project/Team knowledge.

- Original program relations: `ORG-04`, `ORG-05`, `E-IDN-02`, `E-IDN-04`, `E-VER-07`, `A-15`.
- Proposed integration touchpoints: `apps/api/agentic_company/agent_knowledge_policy.py`, `apps/api/agentic_company/context_preview.py`, `apps/api/agentic_company/memory_records.py`.
- Locks to resolve at assignment: `memory-scope-policy`, `workspace-membership`, `conversation-context`.

### MEM-09-01 — User, Agent, Project, Team and Workspace scope policies

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-02, MEM-00-03.

Deliverables:

- Implement explicit memory audience/purpose policies inside one Workspace with caller/Agent/Project intersections and current group membership.

Acceptance contract:

- Subject identity is not ownership; no unconfigured Project inheritance; direct API, context and graph paths apply identical deny precedence.

### MEM-09-02 — Reviewed sharing and audience-safe derivation

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-09-01, MEM-02-06.

Deliverables:

- Provide explicit private-to-shared proposals, exact audience preview and consent.
- Generate shared artifacts only from authorized actual input sets.

Acceptance contract:

- Permission change between preview and publish rejects; removing private citations is not sanitization; shared text is regenerated when any nonisolated input is revoked.

### MEM-09-03 — Concurrent team edits and conflict-aware merge

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-09-02, MEM-04-05.

Deliverables:

- Use immutable branches/proposals or native revisions, CAS, meaningful diffs and explicit conflict decisions for collaborative memory.

Acceptance contract:

- Concurrent different edits cannot overwrite silently; merges preserve provenance and disputes; exact replay returns the prior current-authorized result.

### MEM-09-04 — Shared banks and event synchronization

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-09-02, MEM-01-05.

Deliverables:

- Create named native memory collections with bounded membership, subscription cursors and durable change events.
- Keep one canonical write authority.

Acceptance contract:

- Two replicas converge from ordered/idempotent events; revocation blocks stale subscribers; external notifications expose only eligible metadata.

### MEM-09-05 — Agent inheritance and Project context integration

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-09-01, MEM-06-04.

Deliverables:

- Add explicit Agent memory selection and Project/Task context policies while preserving existing Knowledge policy boundaries.
- Provide role changes and removal handling.

Acceptance contract:

- Agent transfer or membership change invalidates pending use; Workspace memory is not automatically Project-eligible; no duplicated context grant overrides current native policy.

### MEM-G09 — Team and organizational memory acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-09-01, MEM-09-02, MEM-09-03, MEM-09-04, MEM-09-05.

Predecessor acceptance gates: MEM-G01, MEM-G04.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- User/Agent/Project/Team/Workspace policies, reviewed sharing, concurrent edits and group revocation pass.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P10 — Interoperability and portability

Scoped API/MCP, reviewable files and loss-aware interchange without vendor dependence.

- Original program relations: `E-MCP-01`, `E-MCP-02`, `E-MCP-03`, `E-MCP-04`, `E-GIT-01`, `E-GIT-02`, `E-INT-06`.
- Proposed integration touchpoints: `apps/api/agentic_company/`, `docs/plan/INTEROPERABILITY.md`, `docs/plan/WORKSPACE_VERSION_CONTROL.md`.
- Locks to resolve at assignment: `memory-interoperability`, `native-protocol-grants`, `config-portability`.

### MEM-10-01 — Versioned native API, SDK and CLI

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-04, MEM-02-06.

Deliverables:

- Expose retain/review/recall/reflect/lifecycle/job/export operations through existing native auth and typed schemas; publish pagination, idempotency and error contracts.

Acceptance contract:

- Clients cannot choose an impersonated principal; malformed scopes/versions fail consistently; read-only clients cannot publish or erase.

### MEM-10-02 — Scoped MCP memory verbs

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-10-01, MEM-09-01.

Deliverables:

- Expose authorized native memory tools/resources with separate read, proposal and approved mutation grants; publish a versioned capability manifest.

Acceptance contract:

- MCP responses match native source visibility; prompt injection in tool data grants nothing; unsupported operations and client cancellation have explicit outcomes.

### MEM-10-03 — Reviewable Markdown and Git interchange

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-10-01, MEM-09-02.

Deliverables:

- Export/import selected shareable Markdown/frontmatter/wikilinks through exact native previews and review; map files to stable record revisions.

Acceptance contract:

- Private records are excluded by default; imports do not activate instructions/Skills or grants; changed files require exact review; Git history erasure limits are disclosed.

### MEM-10-04 — Loss-aware portable bundles and quarantine

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-10-03, MEM-01-04.

Deliverables:

- Define versioned JSONL/manifest bundles for records, provenance, time, lifecycle and referenced assets; implement dry-run mapping, hashes, loss reports and import quarantine.

Acceptance contract:

- Round trip preserves declared fields; malformed/cross-Workspace IDs are remapped safely; tombstones cannot be bypassed; interchange is not represented as a complete backup.

### MEM-10-05 — Optional reference-tool compatibility adapters

Owner: ChatGPT development; Codex validation. Profile: conditional. Initial state: planned / NOT_RUN.

Dependencies: MEM-10-04.

Deliverables:

- Specify capability/version profiles and separate import translators for Hindsight, Mem0, Zep/Graphiti, Letta, Cognee/COGX and GBrain where public interfaces permit.
- No default live dual-write or vendor dependency.

Acceptance contract:

- Each supported edition has independent source/fixture evidence and loss report; unavailable/private APIs remain unsupported, not simulated parity; adapter input grants no native permissions.

### MEM-10-06 — Change events and controlled webhook delivery

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-10-01, MEM-09-04.

Deliverables:

- Reuse native transactional outbox and explicit destination grants for safe memory change notifications, cursor replay and delivery receipts.

Acceptance contract:

- No automatic external delivery without configured authority; duplicate delivery is idempotent; revoked recipients receive no new content; secrets stay out of event payloads.

### MEM-G10 — Interoperability and portability acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-10-01, MEM-10-02, MEM-10-03, MEM-10-04, MEM-10-06.

Conditional profile card: MEM-10-05 requires separate per-product/edition evidence; unavailable adapters are not prerequisites for native interoperability.

Predecessor acceptance gates: MEM-G03, MEM-G09.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Native API/MCP, portable bundles, Git interchange and declared compatibility profiles preserve authority and report losses.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P11 — Memory Studio and user control

A usable inspect/edit/resolve/forget workspace connected to actual memory state.

- Original program relations: `A-15`, `UX-20`, `E-UX-03`.
- Proposed integration touchpoints: `apps/web/src/`, `apps/api/agentic_company/memory_studio.py`.
- Locks to resolve at assignment: `web-knowledge`, `web-team`, `memory-studio`.

### MEM-11-01 — Memory library, review inbox and editor

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-03, MEM-02-06.

Deliverables:

- Extend current accepted UI patterns with scoped lists, typed filters, candidate decisions, exact edit/review and useful empty/blocked/loading states.

Acceptance contract:

- Every displayed row is current-authorized; review scope/version is visible; no UI button promises an unsupported API action.

### MEM-11-02 — Revision and temporal timeline

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-11-01, MEM-04-03.

Deliverables:

- Show immutable revisions, diffs, valid/recorded time, lifecycle changes and exact source links with timezone/calendar clarity.

Acceptance contract:

- Historical views cannot expose forgotten text; expired versus erased is clear; keyboard and Persian/English mixed text remain usable.

### MEM-11-03 — Graph, provenance and contradiction workbench

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-11-02, MEM-04-05, MEM-04-06.

Deliverables:

- Provide bounded graph navigation, evidence inspection, merge/split and contradiction review with clear inferred-versus-supported labels.

Acceptance contract:

- No unauthorized labels/edges/counts; user decisions bind exact proposals; stale evidence visibly blocks resolution; large graphs stay paginated/bounded.

### MEM-11-04 — Recall and context debugger

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-06-04, MEM-03-06, MEM-05-04.

Deliverables:

- Explain selected evidence, route, budget, freshness, omitted material, active blocks and actual context manifest; show reflection receipts.

Acceptance contract:

- Inspection reflects actual execution rather than a reconstruction with newer data; denied candidates remain undisclosed; unavailable cache/provider metrics are labeled.

### MEM-11-05 — Privacy, sharing, export and forget journeys

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-11-01, MEM-09-02, MEM-10-04.

Deliverables:

- Provide capture/recall controls, explicit audience preview, retention changes, export and lifecycle progress with residual-retention explanation.

Acceptance contract:

- Forget is immediately reflected in recall; pending physical cleanup is honest; destructive operations use existing appropriate confirmation; navigation never revives old private previews.

### MEM-11-06 — Learning and operations dashboards

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-08-07, MEM-12-02.

Deliverables:

- Display job stages, costs, partial indexing, dream/lesson proposals, evidence, approval/activation state and stop controls using real records.

Acceptance contract:

- No fabricated live activity or quality claims; unknown outcomes and skipped work remain distinct; desktop/mobile/accessibility validation belongs to Codex.

### MEM-G11 — Memory Studio and user control acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-11-01, MEM-11-02, MEM-11-03, MEM-11-04, MEM-11-05, MEM-11-06.

Predecessor acceptance gates: MEM-G04, MEM-G05, MEM-G06, MEM-G08, MEM-G09, MEM-G10.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Desktop/mobile, keyboard and multilingual memory workflows reflect real API state and current access.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P12 — Operations, privacy and recovery

Bounded cost, observability, robust indexes and deletion-safe recovery.

- Original program relations: `RUN-07`, `OPS-01`, `OPS-02`, `OPS-03`, `E-OPS-01`, `E-OPS-02`.
- Proposed integration touchpoints: `apps/api/agentic_company/`, `apps/api/migrations/versions/`, `docs/DEPLOYMENT.md`.
- Locks to resolve at assignment: `memory-operations`, `db-schema`, `restore-authority`.

### MEM-12-01 — Quota, cost and backpressure integration

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-05.

Deliverables:

- Reuse native Workspace/Agent/Project budgets and reservations for extraction, embeddings, reflection, reranking and maintenance; add finite per-operation work limits.

Acceptance contract:

- Both USD and Codex-credit ledgers remain correct; unknown outcomes retain capacity; exact replay works at capacity; settlement releases once; no unadmitted background model call.

### MEM-12-02 — Telemetry, audit and quality observability

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-05, MEM-00-05.

Deliverables:

- Instrument stage/queue latency, freshness, hit rate, recall failures, tokens/cost, privacy-safe trace IDs and deletion progress; connect native Operations.

Acceptance contract:

- Metrics distinguish pending/partial/failed/skipped states; traces connect source/job/context/outcome; diagnostics do not leak private memory or credentials.

### MEM-12-03 — Index lifecycle, repair and scale controls

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-03-02, MEM-04-01, MEM-01-04.

Deliverables:

- Manage index generations, resumable builds, atomic cutover, lag, compaction, partitioning and bounded repair with deterministic lexical fallback.

Acceptance contract:

- Interrupted/failed builds never advertise complete coverage; missing or poisoned entries can be rebuilt; restricted workers cannot alter canonical truth; erased rows stay fenced.

### MEM-12-04 — Encryption, secrets and processing boundaries

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-01-07, MEM-01-04.

Deliverables:

- Integrate supported storage/transport encryption and key rotation with existing secret handling; enforce model data-egress and tenant-sensitive diagnostics policy.

Acceptance contract:

- Key rotation and unavailable keys fail safely; no secrets in memory/exports/logs; processing consent applies to rerank/embedding as well as generation; controls state actual deployment guarantees.

### MEM-12-05 — Deletion-safe backup and restore

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-12-03, MEM-12-04, MEM-10-04.

Deliverables:

- Extend backup inventory and read/dispatch restore fences; reconcile against a separately durable current deletion/revocation journal before rebuilding projections.

Acceptance contract:

- Old backup content cannot override newer tombstones/authority; absent/unverifiable current journal keeps reads and dispatch blocked; restored memory never restarts unapproved jobs.

### MEM-12-06 — Performance, capacity and resilience controls

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-12-02, MEM-12-03, MEM-07-05.

Deliverables:

- Implement bounded per-tenant concurrency, overload responses, cancellation and operator tuning from measured load/quality results.
- Publish supported dataset and hardware profiles.

Acceptance contract:

- Codex measures mixed-scope load, queue saturation and recovery; finite memory/time/spend limits hold; conditional cache profiles are measured separately and cannot hide native regressions.

### MEM-G12 — Operations, privacy and recovery acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-12-01, MEM-12-02, MEM-12-03, MEM-12-04, MEM-12-05, MEM-12-06.

Predecessor acceptance gates: MEM-G01, MEM-G03, MEM-G04, MEM-G07, MEM-G10.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- Quotas, restricted storage, telemetry, scale, repair and deletion-safe backup/restore meet declared operating profiles.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

## MEM-P13 — Integrated rollout and acceptance

A documented, gated native memory candidate with honest profile support.

- Original program relations: `E-GATE-04`, `A-16`, `E-GATE-05`, `A-17`.
- Proposed integration touchpoints: `docs/FEATURES.md`, `docs/PUBLIC_READINESS.md`, `docs/plan/memory/`, `README.md`.
- Locks to resolve at assignment: `memory-release-profile`.

### MEM-13-01 — Feature flags and staged native rollout

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-06-06, MEM-09-05, MEM-12-01.

Deliverables:

- Add explicit manual/suggestion/auto-private and recall/graph/learning/cache profile flags with safe defaults, source-pinned rollback and current-policy fences.

Acceptance contract:

- Disabled features cannot run jobs or spend; enabling one feature does not activate unrelated sharing/Skill changes; rollback preserves data and evidence.

### MEM-13-02 — Upgrade, operator and user documentation

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-10-04, MEM-12-05.

Deliverables:

- Document existing-data migration, supported profiles, configuration, troubleshooting, retention/export/restore limitations and user workflows; preserve historical acceptance.

Acceptance contract:

- Instructions match actual implemented paths; Codex records clean/upgrade/recovery evidence; unimplemented adapters/model profiles stay explicit.

### MEM-13-03 — Integrated native memory journeys

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-05-05, MEM-08-07, MEM-09-05, MEM-11-06.

Deliverables:

- Complete application integration for personal continuity, Project temporal knowledge, reviewed team sharing, governed skill learning and forgetting across derived stores.

Acceptance contract:

- Each journey produces exact native records/evidence and respects current grants; no synthetic success replaces real eligible runtime results; memory never changes main Task semantics.

### MEM-13-04 — Capability manifest and release handoff

Owner: ChatGPT development; Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-13-01, MEM-13-02, MEM-13-03, MEM-12-06.

Deliverables:

- Publish exact candidate/profile capabilities, limits, original-card crosswalk, remaining gaps and ownership; prepare evidence-backed release/rollback decisions.

Acceptance contract:

- Full-memory target remains open while required capability evidence is missing; optional profiles have separate explicit statuses; no production release/main promotion is authorized by this plan.

### MEM-G13 — Integrated rollout and acceptance acceptance

Owner: Codex validation. Profile: native. Initial state: planned / NOT_RUN.

Dependencies: MEM-13-01, MEM-13-02, MEM-13-03, MEM-13-04.

Predecessor acceptance gates: MEM-G00, MEM-G01, MEM-G02, MEM-G03, MEM-G04, MEM-G05, MEM-G06, MEM-G07, MEM-G08, MEM-G09, MEM-G10, MEM-G11, MEM-G12.

Deliverables:

- Pinned test definitions, actual commands/results and sanitized exact-source evidence for every declared profile.
- Record PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN distinctly; report production defects to ChatGPT.

Acceptance contract:

- All required predecessor gates for the declared release scope pass, integrated journeys are evidenced and unsupported profiles remain explicit.
- Missing required evidence, skipped required checks or any mandatory safety failure prevent acceptance.

