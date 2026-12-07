# Native Memory implementation contracts

Status: **proposed interfaces and initial limits**, not installed API behavior. Applies to the supplemental `native-memory-v1` program. These contracts reduce choices for implementing agents; existing public API compatibility and stronger current native limits take precedence. MEM-00-04 freezes the exact integration mapping before source implementation. Read [architecture](ARCHITECTURE.md) for the authority and lifecycle semantics.

## 1. File and ownership map

Verified existing integration points at baseline `82919fc2fe9baac09bbced0f62bd57e28556ed50`:

| Concern | Existing source | Proposed extension responsibility |
| --- | --- | --- |
| Records and revisions | `apps/api/agentic_company/memory_records.py` | Typed records, lifecycle and CAS; keep existing public operations compatible |
| Proposals | `apps/api/agentic_company/memory_proposals.py`, `memory_proposal_models.py` | Model/private-policy candidates and exact review decisions |
| Source authority | `apps/api/agentic_company/memory_provenance.py` | Multi-input derivation and current source eligibility |
| Recall | `apps/api/agentic_company/memory_search.py`, `knowledge_search.py` | Hybrid profiles and exact result receipts |
| Ingestion/index | `apps/api/agentic_company/knowledge_import_jobs.py`, `knowledge_index.py`, `knowledge_lifecycle.py` | Reuse durable source lifecycle and generation conventions |
| Context | `apps/api/agentic_company/context_preview.py`, `conversation_compaction.py`, `task_context_packet.py` | Active blocks, exact summaries, Project memory integration |
| Allowance | `apps/api/agentic_company/model_budget_policy.py`, `model_budget_units.py`, `model_budgets.py`, `workload_quotas.py` | One native reservation/usage authority for memory work |
| Routes | `apps/api/agentic_company/authorized_routes.py` and the current API registration | Reuse native principal and permission registration |
| Migration files | `apps/api/migrations/versions/` | Allocate the next compatible migration under the schema lock |
| User interface | `apps/web/src/MemoryPanel.tsx`, `MemoryStudio.tsx`, `AssistantContext.tsx`, `ConversationCompaction.tsx` | Extend existing screens and loading/blocked/review behavior |

Potential new files such as `memory_contracts.py`, `memory_jobs.py`, `memory_graph.py`, `memory_reasoning.py`, `memory_cache.py` and `memory_portability.py` are **proposed names**. Create a module only when its assigned card needs that responsibility. Do not copy all memory code into a new subsystem or create parallel auth, Task, model-spend or Skill-activation owners. Existing tests are read-only to ChatGPT; Codex owns test changes.

## 2. Common request and result envelopes

The following are proposed domain DTOs. They do not declare new working routes. Native transport adapters map them to current conventions; do not rename a current endpoint or error solely to match this document.

### AuthorityContext — server constructed

Required: native principal identity, Workspace ID, current authenticated session/service grant, operation purpose, effective Agent and optional Project/Team scope, policy generation and revocation epoch. Resolve these server-side. Client-provided IDs identify requested resources, never establish their authority. Resolve all references within the Workspace before loading private content.

### SourceRef — exact content identity

Required: native resource kind, resource ID, exact revision identity, SHA-256, source event/receipt identity where applicable and evidence location. Evidence locations use one explicit versioned variant: text interval with `offset_unit` (`unicode_codepoint` or `utf8_byte`), page plus bounded region, structured table cell range, code file/line range with immutable blob hash, or media time interval with asset hash. Existing Python string/character offsets retain `unicode_codepoint` semantics; never reinterpret stored offsets as bytes in place. New byte-based profiles require lossless adapters to legacy codepoint spans and bind both forms to the same original hash. Use half-open intervals. Runtime normalization must preserve a map to the original text/bytes, including Persian and emoji. A free-text URL or unchecked hash is not an eligible source.

### MutationEnvelope

Required for writes: `request_id`, schema version, exact target ID or create intent, `expected_version`, payload, source refs, requested scope/purpose and applicable policy identity. In the new service contract, `expected_version=0` means create-only and positive integers mean CAS against an existing record; legacy transports retain their old compatible create semantics. The idempotency digest covers normalized operation, principal/scope, policy, source identities and payload. The same key with changed input returns an atomic conflict.

### MemoryRecordView

Return stable record ID, revision/version/hash, kind, subject, authorized scope, language, review class, epistemic state, lifecycle, valid/recorded time where applicable, retention metadata, safe source refs, derivation identity and content only when currently eligible. Record metadata is subject to authorization too. Do not expose hidden source names/counts through a view. An erased record may return an authorized content-free tombstone; a caller without access receives the native non-disclosing response.

### OperationReceipt

Return operation ID, request ID, exact input/policy digest, target revision, stage state, per-stage status, job IDs where queued, exact output identities, admitted/used/settled cost and safe blocker details. Use `complete`, `partial`, `pending`, `blocked` and `unavailable` for business projection status. Do not confuse these with Codex evidence verdicts. Successful capture can return `pending` indexing; it cannot report fully searchable by implication.

### RecallRequest and RecallResult

Request: query, declared native retrieval profile, allowed filters, optional `valid_at` and `known_at`, explicit reference timezone/calendar where needed, result limit and context budget. Authority is still server-constructed. Do not accept arbitrary SQL, graph language or executable filter expressions.

Result: ordered exact `MemoryRecordView`/evidence items, selected spans, route/profile versions, index generations, freshness, authoritative source/policy epoch, bounded score components, omissions/degradation and a receipt ID. Include `complete`, `partial`, `pending` or `blocked` with safe reasons. `total` or approximate counts may be shown only for the caller's authorized collection, never the unfiltered corpus.

In MEM-P03, entity signals mean exact extracted metadata/name/ID matches from MEM-02-03. They do not create an entity registry, merge aliases or traverse typed relationships. MEM-P04 owns canonical entities and alias resolution; MEM-04-04 integrates that graph route into recall. Keep these profiles labeled separately.

## 3. Operation semantics

| Domain operation | Inputs | Output / atomic boundary | Required failure behavior |
| --- | --- | --- | --- |
| `retain` | MutationEnvelope, eligible sources, exact capture policy | Source/event record and outbox atomically; proposal or manual active record according to policy | Reject stale source, denied purpose, unsupported source, malformed content or quota before publication |
| `review` | Proposal ID/version/digest and accept/edit/reject decision | Exact decision plus resulting memory revision in one transaction | Changed source/audience/proposal blocks; human review is not inferred from agent output |
| `revise` | Target version and new content/source refs | New immutable revision plus CAS current pointer and outbox | Conflict leaves no partial revision/current-pointer change visible |
| `recall` | RecallRequest | Authorized exact evidence plus receipt | Declare unavailable index/degraded route; no unauthorized candidate egress |
| `reflect` | Exact question, eligible source/cohort, output schema and allowance | Admitted bounded job; derived output only after current input rechecks | Unknown/cancelled/stale work stays blocked or partial; no implicit spending retry |
| `share` | Exact record/proposal, audience and publication confirmation | New scoped version/publication decision; preserved origin | Current audience and every generation input must be eligible; no citation-only sanitization |
| `supersede` | Old/new exact claims and reviewed temporal decision | New relationship/state, history retained | Evidence drift requires a new decision |
| `forget` | Exact target/version and lifecycle intent | Immediate eligibility withdrawal, deletion epoch and cleanup outbox | A delayed worker cannot republish; exact replay returns current-authorized receipt |
| `erase` | Exact scope/target set and required native confirmation | Durable erasure job and per-store receipts | Distinguish immediate withdrawal from pending physical/backup/provider cleanup |
| `export` / `import` | Exact eligible selection / versioned manifest | Scoped snapshot / quarantine plus dry-run mapping | Reject path traversal, oversized bundles, invalid hashes and inherited foreign authority |
| `activate_procedure` | Existing native reviewed Skill candidate | Existing Skill activation path only | Memory operations cannot perform this implicitly |

Transport conventions: reads use existing read semantics, eligible creation can return native 201/202 where appropriate, CAS/idempotency/stale review conflicts use the existing 409 convention, malformed input uses current validation responses, scope denial follows native 403/404 non-disclosure and saturation follows native quota behavior. MEM-00-04 must map every operation to the actual registered routes and existing error envelope before implementation. This is a compatibility check, not an invitation to invent unsupported endpoints.

Proposed new domain reasons, if no compatible current reason exists: `MEMORY_SOURCE_STALE`, `MEMORY_SCOPE_CHANGED`, `MEMORY_VERSION_CONFLICT`, `MEMORY_IDEMPOTENCY_CONFLICT`, `MEMORY_DERIVATION_STALE`, `MEMORY_PROFILE_UNAVAILABLE`, `MEMORY_EVIDENCE_INSUFFICIENT`, `MEMORY_JOB_OUTCOME_UNKNOWN`, `MEMORY_ERASURE_PENDING` and `MEMORY_RESTORE_RECONCILIATION_REQUIRED`. Preserve current reasons such as `MEMORY_INDEX_REQUIRED`; do not turn operational failures into empty successful results. Safe errors must not reveal that a hidden record exists.

## 4. Initial finite limits

These are **proposed conservative ceilings**, not current measured capacity or permissions to expand existing limits. Effective limits are the minimum of native configured policy, admitted allowance, this profile and current model/provider capability. Changes require a documented profile version and Codex evidence. Pagination must not imply unbounded background work.

| Limit | Initial value / behavior |
| --- | --- |
| Manual fact/preference/procedure text | Preserve existing 2,000-character record bound; larger source material stays referenced/chunked |
| User request ID | Up to 128 characters; persist a content-free replay identity through erasure where needed |
| Source refs per candidate | 16; excess requires an explicit separately bounded aggregate job |
| Candidate proposals per extraction job | 32; further proposals require another admitted stage/job |
| Source text per extraction batch | 32 KiB eligible UTF-8, also bounded by native token allowance; chunk with offset mapping |
| Recall query | Existing route retains 120 characters; a versioned richer route may accept up to 2,048 characters |
| Recall results | At most 20 per page; cursor is bound to scope, profile and corpus generation |
| Ranked candidate pool | At most 200 per route, at most 4 routes and 800 candidates total per recall |
| Query expansion / decomposition | At most 4 subqueries; aggregate candidate/token/time limits still apply |
| Graph traversal | At most 3 hops, 20 neighbors per expansion, 200 visited nodes and 400 edges total |
| Reasoning plan | At most 8 allowlisted operators; graph, time, model and spend limits compose |
| Model-free recall deadline | 2 seconds hard work deadline initially; return explicit bounded partial/blocker state |
| Model-assisted reasoning | At most 3 admitted model calls and 60 seconds work budget, always subject to stricter native allowance |
| Automatic context selection | Preserve existing 5 Knowledge plus 5 Memory and 8,000 serialized-byte bounds until a separately accepted contract changes them |
| Active blocks | At most 4 selected blocks inside the existing memory/context total; no extra unaccounted context |
| Background memory jobs | At most 2 per Workspace, 1 per Agent and 1 per Project concurrently, within existing global reservations; operator may lower |
| Source/cache invalidation | Eligibility blocks immediately at authority check; asynchronous physical cleanup reports progress and target SLO separately |
| Cache age | Up to 5 minutes for result cache; exact validity and current epochs checked even before TTL expires |
| Portable bundle | At most 10,000 records and 50 MiB total uncompressed for the initial profile; bounded asset references, not unbounded embedded media |

Do not silently expand the current 1,000-visible-record search ceiling. MEM-03-01 replaces that implementation with an indexed/paged profile only after its bounded contract and acceptance exist. Large-model, bulk-media, million-record and special KV profiles must publish separate finite resource budgets rather than inheriting the table without measurement.

## 5. Jobs, publication and erasure sequence

1. Admission transaction checks current authority, source versions, policy and effective limits; reserves finite work/spend and commits intent plus outbox.
2. Worker claim locks the exact stage/generation and rechecks eligibility. A lease is not permission to bypass later revocation.
3. Before any provider send, reconstruct permitted inputs, apply egress policy and native spend fences. Record every actual input, not only citations selected later.
4. Persist stage output privately/quarantined with exact identities. Validate structure and evidence; then recheck authority and deletion epochs before the single atomic publication.
5. Append projections/index jobs using source generation. Repeated messages do not duplicate records or release reservations twice. Unknown effects remain unknown; cancellation does not fabricate provider nonexecution.
6. Forget/revoke advances an authoritative epoch before cleanup. Reads, context assembly and publication check it synchronously. All queued/stale stages lose publication eligibility.
7. Physical erasure records per-store completion, retained metadata and external-copy limitations. Restore must compare against a current independently durable deletion/revocation journal; unavailable reconciliation keeps reads/dispatch blocked.

For UNKNOWN incident episodes, retain only the authorized native status/receipt and blocker. Unsettled generated reply content remains ineligible. Such episodes can preserve operational caution or failure lessons, never verified success.

## 6. Minimum scenarios each implementation packet must bind

Each packet chooses applicable concrete input/output cases, not only a phrase such as "add tests":

- An eligible happy path with exact expected record/revision/source/receipt values.
- Identical replay, altered payload with the same request ID, stale version and two concurrent writes.
- Revocation at admission, claim, pre-send, pre-publication and later inspection.
- Source deletion/expiry during extraction, graph/index build, cache fill and restore.
- Hidden record/neighbor/count/citation and external reranker egress denial.
- Empty, malformed, unsupported and over-limit inputs with exact safe error behavior.
- Missing model/index/provider, timeout/cancellation/UNKNOWN outcome and fallback or blocker semantics.
- Existing manual-memory and ordinary non-memory conversation compatibility.

These are future Codex assignments. Source authors read their implementation and diff; they do not execute the scenarios, add test code, run plan validators, build or deploy. A code comment or static review cannot substitute for the evidence.
