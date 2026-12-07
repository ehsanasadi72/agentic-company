# Native Memory phased roadmap

Status: planning only; implementation starts in a later authorized assignment. Use [the catalog](memory-program.json) for exact dependency IDs and [the ledger](memory-progress.json) for actual progress. Every development card and acceptance gate is initially planned / NOT_RUN.

## Outcomes and gate sequence

| Phase | Focus | Development cards | Codex gate | Outcome |
| --- | --- | ---: | --- | --- |
| MEM-P00 | Contracts and scope | 5 | MEM-G00 | A precise memory vocabulary, native authority contract and measurable target. |
| MEM-P01 | Lifecycle, storage and authorization | 7 | MEM-G01 | Versioned, authorized memory with durable jobs and complete lifecycle fences. |
| MEM-P02 | Ingestion and extraction | 6 | MEM-G02 | Source-bound candidates from native work, documents and supported media. |
| MEM-P03 | Hybrid recall | 6 | MEM-G03 | Inspectable lexical, semantic, entity and temporal retrieval with exact citations. |
| MEM-P04 | Temporal knowledge graph | 6 | MEM-G04 | Typed entities and source-backed claims that preserve change and disagreement. |
| MEM-P05 | Grounded reasoning and reflection | 5 | MEM-G05 | Bounded multi-hop, temporal and numerical answers with explicit evidence and uncertainty. |
| MEM-P06 | Working memory and context | 6 | MEM-G06 | Small active memory, durable session state and reviewed compaction inside native execution. |
| MEM-P07 | CAG and cache reuse | 5 | MEM-G07 | Eligible context reuse with accurate cache labels, isolation and revocation. |
| MEM-P08 | Consolidation and procedural learning | 7 | MEM-G08 | Budgeted maintenance, evidence-linked insights and evaluated Skill candidates. |
| MEM-P09 | Team and organizational memory | 5 | MEM-G09 | Explicit sharing, multi-agent collaboration and isolated Project/Team knowledge. |
| MEM-P10 | Interoperability and portability | 6 | MEM-G10 | Scoped API/MCP, reviewable files and loss-aware interchange without vendor dependence. |
| MEM-P11 | Memory Studio and user control | 6 | MEM-G11 | A usable inspect/edit/resolve/forget workspace connected to actual memory state. |
| MEM-P12 | Operations, privacy and recovery | 6 | MEM-G12 | Bounded cost, observability, robust indexes and deletion-safe recovery. |
| MEM-P13 | Integrated rollout and acceptance | 4 | MEM-G13 | A documented, gated native memory candidate with honest profile support. |

The gates depend on preceding acceptance evidence as recorded in each phase's `acceptance_prerequisites`. Source cards depend on integrated interfaces through `implementation_dependencies`, not on elapsed time. Original-card mappings are traceability only; retain their original requirements and prerequisites. Conditional dependency fields apply only to their specified profile.

## Recommended implementation waves

### Wave A — freeze contracts and native foundations

Start with MEM-00-01. Then MEM-00-02 (harness/operations) and MEM-00-03 (policy) can be authored in parallel after the vocabulary is stable. MEM-00-04 freezes schemas/compatibility; MEM-00-05 freezes the measurement protocol. Continue with MEM-01-01/02 and lifecycle, provenance, jobs and privacy. After MEM-01-05, bring MEM-12-01 quotas and MEM-12-02 telemetry forward. Paid extraction must not start before its allowance integration exists.

Exit: exact native source/data contract, preserved existing memory records, durable job receipts, current authority and clear deletion fences. Codex owns MEM-G00/G01 evidence. Development can proceed against integrated contracts while independent acceptance work continues, subject to unresolved safety/contract blockers.

### Wave B — capture, retrieval and usable personal memory

Build MEM-P02 in dependency order, preserving manual/extractive use. After source-adapter integration, MEM-03-01 lexical indexing can progress while model extraction is completed. Choose embedding/storage profiles only after the benchmark decision. Add hybrid recall and exact citations, then MEM-P06 active blocks, session state, compaction and native hooks. Bring MEM-11-01 library/review UI forward once its backend dependencies exist; do not defer all UI work to the last phase.

Exit: an authorized source becomes an inspectable memory candidate, a controlled decision publishes it, a later native task recalls exact eligible evidence and the user can inspect/correct it. Exceeding an old bound requires the new indexed/budgeted contract, not simply removing the check.

### Wave C — temporal graph, reasoning and collaboration

MEM-P04 adds typed claims, entity resolution, valid/recorded time, bounded traversal and conflicts. MEM-P05 adds query routing, auditable operators, deterministic calculations, reflection and profiles. MEM-09-01 policy can begin after MEM-01-02; later shared-merge work joins graph conflict handling. Project memory support is explicit new integration, because the baseline rejects it. Extend timeline/provenance UI alongside the corresponding backend cards.

Exit: a user can ask what was valid then, what the system knew then, and why current evidence disagrees; sharing and graph paths preserve current access. Native Task/Run lifecycle semantics remain unchanged by memory design.

### Wave D — managed reuse, learning and interoperability

MEM-P07 adds eligible cache layers and context bundles; actual KV support is conditional. MEM-P08 adds scheduled consolidation, controlled insights, verified experience and pending evaluated Skills. MEM-P10 adds API/MCP and loss-aware interchange. Optional vendor adapters are isolated from native execution. Finish Memory Studio context, privacy and learning views with their real receipts.

Exit: background learning is finite, interruptible and inspectable; useful procedures remain candidates until exact native evaluation/review/activation. A saved page, cached summary or model self-review does not become authority or proof of quality.

### Wave E — operational completion and integrated candidate

Complete MEM-P12 indexing/repair, key handling, scale and deletion-safe restore against a current non-rollback journal. MEM-P13 packages feature flags, upgrade/user/operator documentation, integrated journeys and capability/support manifests. Codex completes the declared-profile gates and reports every failed/skipped/blocked/not-run case. No production publish or main promotion is implied.

Exit: an exact native candidate has genuine evidence for its advertised profile, a truthful support matrix, reproducible operating limits and explicit remaining conditional gaps. Full 80-card coverage is not claimed when optional profiles are merely unavailable.

## Parallel ownership rules

| Lane | Can progress after | Shared contracts that require coordination |
| --- | --- | --- |
| Records/lifecycle | MEM-00-04 | Memory revisions, source provenance, schema migrations and membership fences |
| Capture/jobs | MEM-01-02/05/07 | Memory proposals, native reservations, source import lifecycle |
| Recall/graph | Eligible adapters and canonical records | Exact source refs, index generations, graph schema and retrieval budgets |
| Context/UX | Assigned source interfaces integrated | Context manifest, Task/Run hooks, web types and accepted design |
| Operations/interop | Relevant authority and job interfaces | Quotas, audit, restore journal, native protocol grants and exports |
| Codex validation | A pinned reviewable source slice | Tests/evidence only; production defects returned to ChatGPT |

Parallel workers receive disjoint exact write paths and one card/work packet each. A broad phase does not grant ownership of the entire API or database. Lock actual shared files/contracts using the existing coordination workflow. Pin migration numbers only at implementation time. Reconcile concurrent Codex evidence and preserve existing PRs.

## Definition of done and reporting

A development card can become `source_integrated` only after its complete assigned behavior is merged into `develop`, documented with exact source and its Codex handoff. It remains unaccepted until applicable evidence passes. Partial source work remains `in_progress`, even if the feature title appears in a file.

A validation gate becomes accepted only when its required source cards, predecessor gates and declared-profile checks have applicable exact-source evidence, without required skips or unhandled failures. A single aggregate PASS must not hide an untested cache, storage, language or adapter profile. See [Codex handoff](CODEX_HANDOFF.md).

Publish three separate views: planned scope, integrated source, accepted behavior. Keep the original program's 171-card status separate from supplemental memory progress. A new accepted memory receipt can also support an original card only if Codex explicitly verifies that original card's complete criteria and prerequisites.

No calendar estimates are asserted. Schedule from dependency-ready work, measured complexity, file ownership and the owner's later implementation priorities.
