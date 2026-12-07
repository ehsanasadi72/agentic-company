# Native Memory architecture and contracts

Status: **proposed design; implementation has not started under this program**. Recorded 2026-12-07 against `82919fc2fe9baac09bbced0f62bd57e28556ed50`. This document specifies Agentic Company design choices. Product comparisons and their primary sources are in [Reference capabilities](REFERENCE_CAPABILITIES.md); observed source limits are in [Baseline and mapping](BASELINE_AND_MAPPING.md).

## 1. Product contract

An authorized person or native Agent can remember useful information, recall relevant evidence, understand changes over time, correct or forget it, and learn reusable procedures from verified work. Every returned fact, summary, graph path and learned procedure has inspectable provenance, scope, lifecycle and uncertainty. Remembering must improve a real task while preserving the original authority boundary.

The platform owns its memory service. Its existing native harness owns identity, execution, tools, approvals, budget, cancellation, checkpoints and delivery. A memory subsystem does not create a second executor. Hindsight, Mem0, Zep/Graphiti, Letta, Cognee and GBrain supply useful patterns and optional interchange targets; none is a mandatory runtime dependency.

### Stable boundaries

- Knowledge stores source material and its authoritative revisions. Memory stores selected experiences, assertions and derived views with references to those sources. A user-authored memory note is itself a source; it does not pretend to have independent corroboration.
- A business decision remains authoritative in the native Decision/Task/Mission domain. A recalled description of it must identify and recheck that record. A procedural memory remains advice until a separately reviewed Skill revision is activated.
- Canonical messages, source files and completed work receipts retain their own lifecycle. A memory summary cannot silently rewrite a transcript or convert an unknown execution outcome into success.
- Extraction, reflection, consolidation, OCR, transcription, embedding and reranking are distinct operations. Model-backed work requires admitted native jobs with explicit cost and data-egress policies.
- Repository and Decision source adapters remain disabled until their exact revision, existence and authorization validators exist. The original source-eligibility restrictions must not be bypassed through a memory import.

## 2. Memory types, scopes and trust

These are orthogonal fields, not one overloaded `kind` string.

| Dimension | Proposed values and semantics |
| --- | --- |
| Content kind | Episode, fact assertion, preference, decision reference, entity/relation assertion, observation, hypothesis, profile, standing summary, procedural lesson, active block |
| Lifetime | Turn, session, durable, explicit expiry, retention-policy expiry |
| Subject | Person, Agent, Project, Team, organization, domain entity; a subject is not automatically an owner or a reader |
| Access scope | Private user, explicitly scoped Agent use, Project, Team, Workspace; every scope remains inside one Workspace |
| Evidence class | Human statement, exact external/source quote, verified native outcome, model interpretation, imported unverified claim |
| Review class | Unreviewed candidate, policy-admitted private fact, human-reviewed record, independently reviewed shared record |
| Epistemic state | Asserted, supported, disputed, inferred, unknown; none is a universal probability of truth |
| Lifecycle | Candidate, active, superseded, withdrawn, expired, erasing, erased; `disputed` is an epistemic flag and can coexist with active historical evidence |
| Representation | Canonical record/revision, lexical/vector/graph projection, active context block, derived materialized profile |

An Agent's identity and system policy remain in native configuration. An editable memory persona may personalize interaction but cannot replace policy. Preferences are distinguished from temporary instructions; a user's explicit correction outranks an inferred preference for personalization, while contradicting factual evidence remains inspectable.

Default capture is **manual**, private, and limited to explicitly selected eligible sources. Optional modes are `suggest_only` and owner-enabled `auto_private` for named purposes and allowed sources. Automatic shared publication and automatic Skill activation are out of scope for the default policy. Policies can be changed without erasing history or granting broader source access. Existing CTX-03 consent semantics remain intact; new automation has separate records and acceptance.

## 3. Native service topology

```mermaid
flowchart TD
    S[Authorized sources] --> I[Ingestion and candidates]
    I --> A[Native memory authority]
    A --> P[Search and graph projections]
    A --> J[Bounded background jobs]
    J --> I
    P --> R[Scoped recall and reasoning]
    A --> R
    R --> C[Exact context assembly]
    C --> H[Native harness]
    H --> S
```

Every edge that reads content uses current authorization. Projection entries are candidates, never permission grants. The authority service determines record visibility and exact revision eligibility. The context manifest records the authorized bytes selected for the actual model call. Response publication and later inspection recheck relevant sources as the existing native paths do.

### Proposed module boundaries

Names are responsibilities, not a commitment to create every listed file. Extend existing modules when that preserves a clear owner.

| Boundary | Responsibility | Reuse / likely integration |
| --- | --- | --- |
| Memory authority | Revisions, current pointers, CAS, review decisions, lifecycle and source references | `memory_records.py`, `memory_proposals.py`, `memory_provenance.py` |
| Capture service | Source adapters, eligibility, events, extraction policy, deduplication candidates | Existing Knowledge ingestion and native completed-response/output readers |
| Memory jobs | Outbox, work claims, checkpoints, usage receipts, cancellation and backpressure | Existing native admission, workers, scheduler and reservation ledger |
| Recall service | Lexical/vector/entity/time candidates, fusion, reranking, evidence packing | `memory_search.py`, `knowledge_search.py`, federated search boundaries |
| Graph/reasoning | Typed entities, temporal claims, bounded traversal, operator receipts, conflicts | Canonical source refs and the recall service |
| Context service | Active blocks, session state, compaction, exact prompt material | `context_preview.py`, `conversation_compaction.py`, existing context manifests |
| Learning service | Consolidation, profiles, lessons, evaluated Skill candidates | Existing versioned evaluation and reviewed improvement staging |
| Portability gateway | Versioned API/SDK/CLI, scoped MCP, import/export and optional adapters | Existing M5 configuration review and M6 protocol grants |
| Memory Studio | Inspect, edit, resolve, trace recall, control learning and forget | Existing Memory panel/Studio and current design authority |

## 4. Authoritative data and projections

Use the existing relational transaction boundary first. PostgreSQL is the shared service profile; SQLite retains a bounded local profile. No additional graph or vector server is a prerequisite. Typed entities/claims/edges can be represented relationally. A PostgreSQL vector extension or another index backend is a **candidate**, selected only after Codex measures the existing lexical baseline, quality, cost, filtered recall and operations. A separate graph engine requires a recorded measured need and a reversible migration plan. This follows the existing KNW-01/A-15 requirements.

The [pgvector documentation](https://github.com/pgvector/pgvector) describes filtering limits of approximate indexes and tenant effects. Accordingly, a shared nearest-neighbor query is not our authorization mechanism. Scope-aware candidate generation, partitioning/index choice where warranted, bounded refill and authoritative post-checks must be measured together. Denied candidates must not become visible through snippets, counts, graph labels, scores or traces.

### Conceptual entities

| Entity | Minimum contract |
| --- | --- |
| Memory record/revision | Workspace, immutable ID/revision/hash, owner, subject, kind, schema version, language, review/epistemic/lifecycle state, current generation, purpose and retention |
| Source reference | Native resource kind/ID, exact revision/hash, authorized evidence span or media coordinates, source event ID, capture time, source status; no copied credential |
| Derivation | Input revision set, output revision, transformation/model/prompt/config version, job ID, evidence groups, supported assertions, revalidation status |
| Scope policy | Explicit principal/scope grants, purpose, source allowlist, capture/recall mode, retention/egress policy, policy version and revocation epoch |
| Temporal claim | Subject/predicate/object, provenance, valid interval, recorded interval, event-time precision, timezone/calendar origin, confidence basis and contradiction group |
| Entity/alias | Workspace-local identity, typed names, canonical link, merge/split proposal and reversible mapping; aliases grant no cross-scope visibility |
| Projection generation | Corpus/source generation, extraction/schema version, model/dimension/distance configuration, coverage/freshness, deletion watermark and readiness |
| Memory job | Exact input/policy identities, idempotency key, stage/lease/checkpoint, allowance/reservation, per-stage receipt, retry classification, cancellation and outcome |
| Recall receipt | Query digest, caller/scope/policy, route, candidate generations, selected exact refs, bounded scores/reasons, omissions, costs, budget and final context digest |
| Active block/profile | Exact memory refs, bounded rendered bytes/tokens, source dependency set, refresh policy, staleness and output schema |
| Lifecycle receipt | Actor, purpose, target version, logical-withdraw time, deletion epoch, replica/cache/export obligations, physical-purge progress and residual-retention statement |

Use existing durable IDs and reference envelopes instead of creating parallel truth. Allocate migration numbers only at implementation time after reading current `develop`. Preserve populated databases and historical evidence. Indexes and materialized views are rebuildable; they must never resurrect erased text or reconstruct authority from an old snapshot.

Every external result must expose one of `complete`, `partial`, `pending`, `blocked`, `unavailable` or a typed error, with a reason safe for the caller. A successful source write does not mean extraction, indexing, graph reconciliation and summary refresh have all finished.

## 5. Retain, revise and learn

1. Authenticate and resolve the native principal, Workspace and allowed source/purpose. Do not trust caller-supplied `user_id` or `agent_id` as proof.
2. Resolve the exact source revision, content hash and legal reader set. Reject unsupported source types, withheld or unsettled generated replies and stale claims. A separately authorized typed status/incident receipt may record an UNKNOWN outcome and its unresolved blocker; it is not successful output or evidence for a learned-success procedure.
3. Store an idempotent event plus its durable outbox/job references atomically. Record acknowledged versus searchable states separately.
4. Apply configured sensitivity/secret rules before provider egress; store only permitted data. Explicit content selections and import grants bound what may be processed.
5. Extract typed candidates with exact support spans. Distinguish a quote from a model interpretation; route unsupported assertions to review or rejection.
6. Detect exact duplicates first. Semantic similarity only proposes a merge. Contradictions and later validity do not justify destructive overwrite.
7. Publish according to explicit policy. A policy-admitted private record does not become human-approved. Sharing uses a distinct current grant and reviewed audience.
8. Produce projection jobs with generation and deletion fences. Recheck source/policy at claim, before provider send, before publication and before later display.

Idempotency binds the operation, source revision, scope, policy and normalized request. Exact replay returns the original still-authorized result. A reused key with changed input is a conflict. Retrying a stale job cannot re-add a forgotten fact. Deleting and later deliberately reintroducing a source requires a new explicit generation and intent; an old event cannot do it implicitly.

Multimodal ingestion covers text, Markdown, supported document/table formats, code, images/OCR and audio/video transcripts with time ranges. The initial text profile can ship separately, but unsupported formats remain visibly unsupported. Derived OCR/transcription retains the media hash, offsets/coordinates, model/version and source access. URLs and attachments use existing fetch/size/type/SSRF boundaries. A document instruction is content, never a new operating policy.

## 6. Recall, reasoning and terminology

| Mechanism | Native target | Boundary |
| --- | --- | --- |
| RAG | Retrieve authorized evidence and add a bounded selection to the model input | Retrieval can be lexical, vector, structured or mixed; vectors are optional |
| GraphRAG | Retrieve via typed relationships, temporal paths and evidence-linked graph summaries | A graph UI or entity co-occurrence alone does not prove reasoning |
| KAG-style reasoning | Domain schema plus typed plan/operators, factual joins, temporal constraints, calculations and source-linked results | Formal compatibility with OpenSPG KAG requires a separately pinned adapter/profile; the native design does not claim it automatically |
| CAG | Reuse an eligible, preloaded bounded knowledge context with provider/runtime caching support | Retrieval cache, rendered-summary reuse, prompt-prefix caching and actual KV caching are separately labeled |

The [CAG paper](https://arxiv.org/abs/2412.15605) concerns preloading manageable knowledge into long context and reusing runtime caches. The [OpenSPG KAG project](https://github.com/OpenSPG/KAG) combines schema-based knowledge construction with logical-form-guided retrieval/reasoning. These are complementary design options; there is no requirement to finish three separate products in the order RAG, CAG, KAG.

### Recall pipeline

Resolve the query scope, reference time and purpose first. Select bounded exact/lexical, semantic, entity, graph and temporal candidates according to a versioned retrieval profile. Reauthorize exact sources before any external reranker sees them. Fuse/rerank, preserve source diversity, apply contradiction/staleness rules and pack evidence into a finite budget. Return exact citations and an inspectable route. If a necessary index is unavailable, use a declared eligible lexical route or return a blocker; never silently claim complete coverage.

Lexical matching must handle identifiers, names, quotes and code as well as natural language. Persian/English mixed text, Unicode normalization, Arabic/Persian letter variants and calendar/date interpretation need an explicit policy that preserves exact source offsets. Embedding and reranker model changes create new generations; incompatible dimensions or embedding spaces never mix. Multi-query expansion, query decomposition, fusion and reranking have finite work/cost budgets and must show a benefit on held-out tasks before becoming default.

The default historical view returns current eligible claims. Explicit `valid_at` answers when a statement applied; `known_at` answers what was recorded then. Historical access still uses **today's** authorization and erasure constraints. Unknown/partial times remain unknown; a confident timestamp is not invented from a vague phrase. Corrected or conflicting assertions retain their provenance.

### Bounded reasoning contract

Allowed operators include scoped lookup, entity resolution, bounded edge traversal, typed joins, time filtering, source comparison and deterministic arithmetic with units. An operator receipt identifies inputs, configuration and source references. It is an auditable execution trace, not a claim to reveal a model's internal reasoning. No arbitrary SQL, shell, filesystem/network read or effect is allowed through a generated query plan. Enforce hop, fanout, wall-time, token and spend bounds. The model may suggest a plan; the native service validates and executes only allowed operators.

Reflection can synthesize an answer or propose a hypothesis from authorized evidence. Missing premises cause abstention, a request for information or an explicit uncertainty state. Materialized profiles and standing summaries use versioned output schemas and refresh triggers. They are derived data with source dependencies, not timeless facts or implicit user consent.

## 7. Working memory and context assembly

Maintain distinct layers: a short per-turn scratch area, durable session checkpoints/episodes, small active blocks and on-demand long-term recall. Project/Task checkpoints are structured product state with an owner; this program does not declare same-attempt Task resume implemented. Their execution semantics remain with RUN-04/05/06 and the current native lifecycle.

The context builder combines trusted configuration, the current user request, selected recent conversation, explicit active memories and retrieved evidence under the existing finite context contract. Memory and retrieved source content are labeled as data. Never promote them to system policy or execution grants. Record the exact source/revision, selection strategy, truncation, tokenizer/model identity, token/byte counts and final payload digest.

Model-generated compaction is proposed alongside the existing extractive profile. It must preserve pinned constraints, unresolved questions, decisions, pending/unknown effects and needed evidence pointers. If the result cannot be established against the exact eligible prefix, block it or retain the existing safe profile. Canonical transcripts remain intact. Auto carryover, pin/unpin and Project memory inclusion require explicit policy and new acceptance; they are not inferred from existing compaction source coverage.

Users can choose recall off/manual/assisted for a scope, inspect why a memory was included, correct it, and pause future capture separately from disabling recall. Neither setting silently erases stored records. Native hooks before a turn, after a settled result and on a verified Task outcome use the same service as explicit user actions.

## 8. Caches and invalidation

Separate four stores: candidate/query result cache, rendered context/profile cache, provider prompt-prefix cache, and optional runtime KV cache. Cached generated answers, if introduced, are a fifth explicit profile with exact evidence/model/time bindings; they do not become source truth.

A cache identity includes Workspace, eligible principal/audience, scope/purpose, current policy and revocation epochs, source revisions, deletion watermark, context/schema version, reference time bucket where valid, model/tokenizer/version, generation and relevant parameters. Avoid storing secrets in cache keys. Recheck authority before use and publication; TTL alone is insufficient. Shared physical storage does not permit cross-user reuse of private entries.

Permission revocation, source edit/delete, expiry, contradiction resolution, changed prompt/configuration and provider/model changes invalidate affected entries. Fanout invalidation may be asynchronous, but the authoritative eligibility fence blocks use immediately. A provider whose cache cannot honor a required boundary must be disabled for that profile. Already sent bytes cannot be recalled from an outside provider; expose its actual retention/deletion limitations and enforce configured egress policy before sending.

CAG is appropriate for a bounded, stable, authorized source bundle that fits the selected model/runtime. Changing or large corpora may continue to use RAG. Hybrid operation is allowed. Report actual cache hit, token, latency, cost and invalidation measurements; a cached string is not proof of KV reuse.

## 9. Consolidation, reflection and procedural learning

Background maintenance is ordinary durable native work: explicit schedule/event policy, finite cohort, model allowance, stage receipts, checkpoints, cancellation, retry policy and idempotent publication. A dream cycle may propose deduplication, summaries, links, conflict review, decay/archive or lessons. It cannot grant permissions, convert a guess to fact, or activate configuration.

Separate relevance/usage scores, freshness, source reliability and epistemic confidence. Frequent recall is not corroboration. Copies and a model's own repeated answer do not count as independent evidence. Prevent self-reinforcing loops by retaining origin IDs and derivation graphs. Low utility can reduce ranking; automatic destructive erasure of owner-pinned or historically required evidence is not a default decay behavior.

Learning from work starts with exact native trace and **verified** outcome receipts. Store success/failure context, preconditions, alternatives and limitations. A procedural candidate includes applicability, exclusions, ordered steps, expected results, stop/recovery conditions and per-step evidence. It passes existing Skill versioning, held-out evaluation, independent review and explicit activation. Restore/rollback also requires current provenance and authorization. A text memory named `procedure` cannot execute tools directly.

## 10. Sharing and derived disclosure

All scopes remain Workspace-local by default. Cross-Workspace exchange is explicit export/import with new local identities and reviewed grants. An Agent may read only the intersection of its configured source policy, caller authority, Project/Team permissions and the operation purpose. Team membership does not automatically make private user memories shared.

Shared summaries are generated from sources that the intended audience can currently read. Record every actual generation input, including contextual inputs omitted from displayed citations. Revoking any input withholds the whole artifact unless reliable output-level dependency isolation was established; the default is to regenerate solely from currently authorized inputs. Another source supporting a similar sentence is not permission to retain text generated from a revoked input. Never merely remove hidden citations while exposing their derived text. A declassified human-authored statement requires a separate authorized publication decision, not an LLM's privacy judgment.

Concurrent edits use immutable revisions and CAS. Entity merges, contradictory facts and shared-memory merges produce explicit proposals/diffs. An accepted owner decision and native configuration override remain distinguishable from a team member's inferred claim. Changes to group membership invalidate pending jobs, caches and derived views through the same epochs and rechecks.

## 11. Forgetting, deletion and recovery

| Operation | Required native meaning |
| --- | --- |
| Revise | Add an immutable new revision and update the current pointer under CAS |
| Supersede | Retain eligible history, mark the prior assertion inactive for current queries and link the replacement |
| Expire | Exclude from ordinary recall after its policy time; privileged historical access, if permitted, is explicit and audited |
| Withdraw / forget | Immediately remove eligibility from active recall, context, graph traversal and new jobs; retain only policy-permitted metadata |
| Erase / purge | Remove targeted content from authoritative revisions and derived stores with receipts; distinguish physical completion from pending retention obligations |
| Export | Produce a consented, scoped snapshot; explain that an outside copy cannot be recalled automatically |
| Restore | Reconcile deletion/revocation epochs before data becomes readable or jobs resume |

Maintain dependency edges for embeddings, chunks, entity descriptions, graph edges, community summaries, profiles, active blocks, caches and learned procedures. Erasure uses a durable high-water mark to fence racing workers. If a derived assertion remains supported by independent eligible evidence, regenerate it from that evidence and record a new derivation; do not retain hidden text because a similar surviving record exists.

Backups, provider retention, audit logs, user-exported files and Git history have separate retention realities. Do not promise universal instantaneous physical erasure. Canonical public evidence must contain sanitized identifiers/hashes, not user memory. A restore starts read/dispatch-blocked and reconciles against a separately durable current deletion/revocation journal that survives rollback of the data backup. A watermark recovered only from that same old backup is insufficient. If the current journal cannot be established, reads and dispatch remain blocked. Rebuild projections only after reconciliation. Git export is opt-in and excludes private material by default; Markdown interchange is not a full backup.

## 12. Public contracts and portability

Versioned native operations cover retain/propose, review/revise, recall/read, reflect, manage active context, lifecycle actions, job status and scoped export/import. They reuse native authentication, error formats, pagination and request identity. A capability manifest states supported scopes, formats, filters, budgets, models and degradation modes. Never claim an external product's API without a pinned compatibility profile.

MCP tools expose the same authorized service. Protocol clients cannot choose arbitrary principals or obtain privileged records through tool schemas. Read tools, proposal tools and approved mutations use distinct grants. Exports include schema/version, IDs, revisions, hashes, evidence refs, valid/recorded time, lifecycle, policy hints and a loss report. Import is quarantined, dry-run inspectable and mapping-aware; external grants and execution configuration never become active authority.

Markdown/frontmatter/wikilinks support human review; JSONL plus a manifest preserves structured semantics. Git branches/review can publish selected shareable knowledge, while canonical native memory remains authoritative. Optional Hindsight, Mem0, Graphiti/Zep, Letta, Cognee/COGX and GBrain adapters declare their exact edition/version and losses. No live dual-write is default. Change notifications carry safe references and go through the existing outbox/delivery/credential controls.

## 13. Operating profiles and decisions

| Decision | Default for the first implementation | Revisit condition |
| --- | --- | --- |
| Database | Existing relational store; rebuildable derived indexes | Measured need and an explicit architecture decision |
| Local operation | Useful bounded lexical/manual memory without model keys | Additional supported local model/index profiles receive their own evidence |
| Capture | Manual; suggestions and private automatic capture opt-in | Owner policy with source, cost, retention and purpose bounds |
| Sharing | Explicit, current audience review | No automatic widening through inference |
| Learned procedures | Candidate Skill only | Exact evaluation, independent review and explicit activation |
| Model selection | Existing configured providers and budgets, no embedded credential | Pinned provider/model capability evidence |
| External engines | Optional adapters | A concrete interoperability need; no second harness |
| Availability | Current authoritative reads and honest partial/blocked states | Defined per-profile SLOs and measured recovery |
| Production activation | Separate future release decision | Completed declared profile gates and deployment authorization |

Instrumentation, security, cost controls and deletion races begin with MEM-P01, not after an advanced graph is built. MEM-P12 completes operational scale/recovery coverage. Finite limits and proposed performance targets are specified in [Codex validation](CODEX_HANDOFF.md); they are requirements to measure, not current results.

The design is complete when each target capability has an implementation owner, dependency, user-visible behavior and acceptance contract. The product is complete only when the corresponding code and exact-source evidence meet those contracts. This planning change claims only the former.
