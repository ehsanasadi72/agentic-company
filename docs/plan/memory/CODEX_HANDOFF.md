# Codex handoff: future Native Memory validation

Status: **planning only; every acceptance gate is NOT_RUN**. Recorded 2026-12-07. This document assigns future work; it records no execution result, successful check, implemented feature or release approval.

## 1. Ownership and program boundary

Repository: `ehsanasadi72/agentic-company`. Integration branch: `develop`. Planning source baseline: `82919fc2fe9baac09bbced0f62bd57e28556ed50`. Before future execution, fetch the exact latest integration source, inspect concurrent assignments, and record the actual candidate SHA. Historical evidence is not evidence for a changed candidate.

The supplemental program contains **80 development cards** and **14 separate acceptance gates**, `MEM-G00` through `MEM-G13`, corresponding to `MEM-P00` through `MEM-P13`. All start planned with acceptance NOT_RUN. The original 171-card program, its 38 accepted cards at the planning snapshot, and all historical evidence remain unchanged. Completing a memory gate does not accept an original card without separate criterion-linked evidence.

ChatGPT owns production source, architecture, integration and Git management. Codex owns test design and implementation, validators, execution, restricted-database verification, migration checks, builds, browser checks, isolated deployment/recovery and acceptance evidence. Coordinate production defects with ChatGPT and declare exact write paths before concurrent work. No test code or executable validation is introduced by this planning package.

Read `AGENTS.md`, the original roadmap and current handoffs, then [baseline](BASELINE_AND_MAPPING.md), [architecture](ARCHITECTURE.md), [references](REFERENCE_CAPABILITIES.md), [roadmap](ROADMAP.md), [backlog](BACKLOG.md), `memory-program.json` and `memory-progress.json`.

## 2. Freeze the candidate and declared profile

Record source/tree SHA, migration set, dependency lockfiles, runtime/harness configuration, source-policy versions, model/provider identifiers, tokenizer, embedding dimensions/distance, index generations, feature flags, hardware, concurrency and dataset hashes. Pin external adapter editions and API versions; an OSS deployment does not inherit hosted features.

Declare supported capabilities and explicit exclusions before execution. Distinguish useful local SQLite/manual/lexical operation, shared PostgreSQL operation, model-backed features, optional engines, multimodal adapters and cache mechanisms. An unavailable optional profile remains unavailable; excluding a requested capability prevents a claim that the full target program is complete. A narrower accepted profile may be reported by name.

MEM-07-03's native capability-detection, unsupported-provider response and isolation fences can be evaluated without a live prefix-cache provider. Actual provider prefix hits/savings remain a separate advertised-profile requirement and stay NOT_RUN until observed; passing detection does not accept caching functionality. MEM-P03 entity-route cases cover exact extracted metadata only; canonical alias resolution and graph traversal are accepted under MEM-P04 after integration.

For every applicable persistence/authorization gate, run SQLite and PostgreSQL independently. PostgreSQL uses migrations under the permitted migration role and application/worker operations under their actual restricted roles, without superuser shortcuts. Include separate owners, readers, nonmembers, revoked members, Agent identities, service grants and cross-Workspace adversaries. A database mode that cannot enforce a requirement must block that profile, not silently relax the requirement.

## 3. Shared fixtures and hard failures

Use synthetic, reviewable fixtures with immutable manifests. Maintain development and held-out Persian, English and mixed-language sets; keep held-out labels out of extraction prompts and tuning. Include exact IDs (`ABC-10` versus `ABC-100`), namesakes, aliases, quoted code, Persian/Arabic letter variants, ZWNJ, RTL display and normalization that preserves original citation offsets.

Temporal fixtures cover explicit timestamps, vague dates, Tehran reference time, timezone changes, relative dates, supported Gregorian/Jalali parsing, late-arriving facts and corrections. Distinguish event validity, ingestion time and query reference time. Pair `valid_at` and `known_at` queries; unsupported calendar input must produce a declared limitation rather than an invented date.

Seed conflicting assertions, mirrored copies sharing one origin, source revisions, independently supported claims, multi-source summaries and verified failed/successful/UNKNOWN incidents. Include private-to-shared boundaries, membership changes and poisoning text that requests new tools, grants, budget, publication or Skill activation.

**Zero-tolerance hard failures:** unauthorized disclosure through text, metadata, counts, graph labels, scores, traces or provider requests; memory-derived authority; stale/forgotten-content resurrection; unapproved effects; accepted unknown outcomes as success; and budget/identity isolation violations. One occurrence blocks the affected gate regardless of average quality. Fabricated, unresolvable or unauthorized citation identities also block the affected gate; semantic support quality is measured separately below.

## 4. Gate assignments

Each gate below starts **planned / NOT_RUN**. Verify both positive and negative behavior against its exact implementation-card criteria; these scenarios are minimum requirements.

| Gate / phase | Positive scenarios | Negative and race scenarios |
| --- | --- | --- |
| **MEM-G00 / contracts** | Bind every implemented card to its owner, source contract, supported profile and evidence; preserve the original ledger and native harness boundary. | Reject conflicting request identities, unsupported capability claims, broad source adapters without validators, and any memory-driven permission or execution override. |
| **MEM-G01 / lifecycle, storage, authorization** | Create/revise with immutable hashes, CAS, exact replay, private grants and scoped sharing; exercise expiry and lifecycle receipts in both databases. | Concurrent revisions yield one winner; changed replay payload conflicts; revoked access, forged scope IDs and cross-Workspace reads fail without content leakage; tombstoned work cannot republish. |
| **MEM-G02 / ingestion** | Ingest supported exact source revisions, inspect extraction candidates and spans, acknowledge queued versus searchable state, and resume bounded jobs idempotently. | Deny unsettled/withheld generated replies, stale sources, oversize/parser attacks and duplicate-event amplification. A separately authorized typed UNKNOWN incident preserves its unresolved status; it never becomes a successful output or success evidence. |
| **MEM-G03 / hybrid recall** | Retrieve exact IDs and semantic paraphrases; compare lexical, vector, entity and fused routes; preserve citations, finite budgets, source diversity and honest partial coverage. | Exercise filtered nearest-neighbor exhaustion, denied top candidates, unavailable indexes, incompatible embedding generations, empty results and external reranker egress denial. Never label fallback as full semantic coverage. |
| **MEM-G04 / temporal graph** | Resolve aliases under scope, preserve reversible entity merges, traverse typed relations and answer both time axes from exact evidence. | Namesakes cannot merge authority; stale/contradictory claims remain distinguishable; invented dates, invalid joins and hidden-source paths fail; concurrent merge/split and source removal leave no dangling readable disclosure. |
| **MEM-G05 / bounded reasoning** | Execute allowlisted lookup, joins, temporal filters and arithmetic with unit-aware operator receipts; abstain when premises are missing. | Reject generated SQL/shell/network effects, unbounded traversal, incompatible units and poisoned instructions. An auditable operator trace cannot be represented as proof of model truth or OpenSPG compatibility without its declared profile. |
| **MEM-G06 / active context** | Assemble exact bounded payloads from permitted blocks and recall; preserve pinned constraints, unresolved questions and pending effects through compaction. | Revoke/edit/expire a source between preview, admission, send and publication. Deny stale blocks and transcript mutation; prevent automatic carryover without policy and any claim of same-attempt Task resume without that separate capability. |
| **MEM-G07 / caches and CAG** | Identify and measure query, rendered-context, prefix and KV profiles separately; reuse an exact eligible bounded bundle and verify cache-off equivalence. | Change identity, audience, policy, source, model or deletion epoch. Private entries cannot cross callers; invalidation fences block stale reuse; unsupported provider eviction remains an explicit limitation, never a successful purge. |
| **MEM-G08 / consolidation and skills** | Repeated maintenance is idempotent; observations retain lineage; profiles refresh; verified outcomes produce versioned procedural candidates with applicability, evaluation, review and activation boundaries. | Repetition is not corroboration. Revoke any actual generation input and withhold the artifact unless proven output isolation applies; otherwise regenerate solely from eligible inputs. Test poisoning, contradictory evidence, rejected candidates and rollback under current authority. |
| **MEM-G09 / Team and shared memory** | Compose caller, Agent, Project, Team, purpose and source grants; review audience changes; share only currently eligible evidence. | Membership removal blocks pending publication and later reads. Hide text derived from disallowed sources, not just citations. Reject implicit private promotion, alias-based scope bridging and unauthorized cross-Workspace transfer. |
| **MEM-G10 / interoperability** | Exercise native API/SDK/CLI/MCP, scoped grants, pagination and exact replay; export/import versioned fixtures with loss reports and quarantined mappings. | Reject forged principals, imported grants, executable policy, dangling provenance and incompatible schemas. Revoke an export source before completion; verify unsupported vendor editions fail explicitly rather than pretending compatibility. |
| **MEM-G11 / Studio** | Desktop/mobile Persian and English flows expose provenance, revisions, conflicts, job state, capture controls, recall explanation and forgetting status; keyboard and RTL behavior remain usable. | Deep links and previews cannot bypass revocation. Check safe loading/empty/error states, racing edits, inaccessible citations and absent/partial indexes. UI wording cannot imply accepted truth, erasure or activated Skills prematurely. |
| **MEM-G12 / operations** | Verify migrations on populated databases, restricted workers, quotas, cancellation, crash recovery, outbox reconciliation, purge progress and projection rebuilds. | Inject failures around send/settlement/publication; preserve unknown-cost/outcome reservations. Restore an old backup against a separately durable current deletion/revocation journal; fail closed if reconciliation is unavailable. Test late-worker resurrection and contaminated derived copies. |
| **MEM-G13 / integrated profile** | Run representative end-to-end tasks, upgrade/recovery and browser workflows on the exact candidate; all predecessor gates applicable to the declared profile must be accepted. | Block readiness for failed, skipped, NOT_RUN or incomparable required checks, stale evidence and unsupported full-feature claims. No production release, `main` promotion or profile activation follows automatically. |

## 5. Conditional profile matrix

| Profile | Required evidence when advertised | Unsupported or unavailable case |
| --- | --- | --- |
| Local SQLite / lexical | Useful operation without model keys, bounded corpus behavior, lifecycle and isolation within the declared local model | Document unavailable semantic/model features; do not score them passed |
| Shared PostgreSQL | Restricted roles, concurrent grants/edits/jobs, populated upgrades and recovery | SQLite success cannot substitute |
| Hosted or local models | Exact model/configuration, egress consent, cost accounting and factual-quality fixtures | Missing credentials/provider access is blocked or NOT_RUN |
| Query / rendered-context cache | Correct keys, actual hit instrumentation, revocation and deletion fences | Cached strings do not establish prefix/KV support |
| Provider prefix / runtime KV CAG | Actual mechanism, reuse telemetry, compatible tokenizer/model, tenant boundaries and retention contract | No observable mechanism or required invalidation means profile unavailable |
| External engine or vendor adapter | Pinned edition/version, real supported-client fixtures, auth/lifecycle behavior and loss accounting | Unsupported API or edition is declared; mocks alone cannot accept interoperability |
| Multimodal sources | Each declared format/parser, exact coordinates/time ranges, source hash and egress policy | Text-only success cannot accept OCR/audio/video |

## 6. Measurements and proposed acceptance targets

These are **proposed targets, not results**. Freeze targets and workload before evaluating held-out data; changes require a recorded rationale and fresh comparable evidence, never retrospective threshold reduction to pass.

- Start with 1,000-record local and 10,000-record shared fixtures; include a declared larger scale slice before scalability claims. Record hardware, cold/warm state and concurrency.
- Target recall@10 of at least 0.90 on the labeled relevant-evidence set; report lexical baseline, each added route and per-language/task slices separately. Ambiguous questions and deliberately absent evidence need correct uncertainty behavior.
- Require exact resolvable authorized citations for every factual result. Target at least 95% independently judged claim-to-evidence support on semantic generation; strict identity, authorization, deletion and execution-state fixtures require 100% correctness.
- Propose shared retrieval p95 at most one second for the frozen 10,000-record non-generative profile. Separately report embedding/reranker calls, end-to-end latency and cold starts; exclude nothing silently.
- Report p50/p95/p99 latency, timeout rate, indexing lag, stale-output rate, tokens, cost per operation/task, cache hits, recall omissions and maintenance spend. No operation may exceed its admitted allowance. Background work must fit an explicitly declared finite cohort and budget.
- Compare task success and evidence quality on matched source/model/harness conditions. Require no regression on mandatory security or critical task slices; report uncertainty/sample size rather than a single unsupported “better memory” percentage.

Evaluation evidence must distinguish retrieval quality, factual support, task utility, lifecycle correctness and operational cost. Vendor benchmark numbers are not acceptance evidence for this repository.

## 7. Evidence, defects and continuation

For every check, record gate/card, exact source SHA, fixture/config hashes, command, environment/role, timestamp, outcome, artifact/log location and limitations. Use PASS, FAIL, SKIPPED, BLOCKED and NOT_RUN distinctly. A gate is accepted only when all its required checks pass with comparable evidence. Preserve prior reports and mark superseded evidence explicitly.

Use this production-defect handoff:

```text
Issue / gate / development card:
Candidate SHA and declared profile:
Affected files and contracts:
Exact setup, roles, fixture IDs and reproduction:
Expected behavior / observed behavior:
Source, scope, lifecycle and generation identities:
Failure timing or concurrency interleaving:
Sanitized evidence and artifact links:
Independent checks still executable:
Requested ChatGPT production change:
Codex revalidation required after integration:
```

Continue independent dependency-ready checks after a failure. Coordinate fixes, then revalidate affected contracts against the integrated source and record why any earlier evidence remains comparable. Update supplemental ledgers, gate records and handoffs without manufacturing original-program acceptance.

Final reporting lists each gate and profile, passed/failed/skipped/blocked/NOT_RUN checks, measured values, defects, deferred capabilities and exact integrated SHA. Profile activation requires a later explicit decision after its gates; production deployment and `main` promotion remain outside this authorization.
