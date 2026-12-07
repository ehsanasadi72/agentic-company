# Memory baseline and original-program mapping

Status: planning only. Recorded on 2026-12-07 against the immutable development source [82919fc2fe9baac09bbced0f62bd57e28556ed50][baseline]. This document inventories source and existing acceptance records; it is not new execution evidence.

## Program boundary

The supplemental memory program uses phases MEM-P00 through MEM-P13, development cards such as MEM-00-01, and separate Codex acceptance gates MEM-G00 through MEM-G13. Every new card and gate starts planned, with acceptance NOT_RUN. The phase guide, card details, catalog and ledger are [ROADMAP.md](ROADMAP.md), [BACKLOG.md](BACKLOG.md), [memory-program.json](memory-program.json) and [memory-progress.json](memory-progress.json).

The original program remains 171 cards with 38 accepted, or 22.2%, at this source snapshot. M7 remains 0 of 12 accepted; its 11 of 12 started cards and 11 of 11 development-bearing cards do not establish feature completion. The memory extension creates no M10, changes no original denominator, and supplies no new original-card acceptance. Historical percentages and evidence remain historical. See the [original roadmap][program-roadmap], [core ledger][core-progress] and [extension ledger][program-progress].

Use the authoritative ledgers and exact evidence when reporting acceptance. At this snapshot, the generated [TASKS index][tasks-index] still labels KNW-03 in_progress, while the core ledger records done with acceptance from PR #132. Historical notes can also precede later acceptance. Do not copy an older index or prose snapshot over the current ledger.

ChatGPT owns future production-source development, architecture and Git integration. Codex owns test implementation and execution, validators, migrations verification, builds, browser checks, isolated deployment, recovery rehearsals and acceptance evidence. The present change is documentation only. No test, build, validator, migration execution, provider call or deployment is recorded as performed by this planning work.

## Existing source and exact limitations

The following statements describe the pinned implementation. A source capability is distinct from acceptance of its entire original card.

| Area | Existing source | Limit or remaining capability | Supplemental extension |
| --- | --- | --- | --- |
| Persistent notes | Owner-controlled fact, preference and procedure records; private or explicitly shared Workspace visibility; immutable revisions, content SHA, confidence basis, expiry, revise and forget. | No native Agent, Team or Project memory partition. A procedure note is text, not an evaluated executable Skill. | MEM-P00 contracts; MEM-P01 lifecycle; MEM-P08 evaluated learning; MEM-P09 scopes. [Memory records][memory-records] |
| Conversation summaries | Private extractive summaries of explicitly selected user messages, pinned to exact source offsets and hashes. The stored revision uses source pins rather than a duplicated summary body. | Up to six excerpts, each at most 350 characters; no model summarization or semantic extraction. | MEM-P02 ingestion; MEM-P06 active context. [Memory summary][memory-summary] |
| Memory proposals | Bounded exact reply excerpts, immutable offsets/digests, owner accept/edit/reject, explicit sharing confirmation, atomic note/decision and exact request replay. | The source must be a current completed, settled private Workspace reply. Project and synthetic replies are excluded. No model extraction, automatic inclusion or semantic contradiction inference. A model_suggested confidence label does not prove a model extraction service exists. | MEM-P02 candidate extraction; MEM-P08 consolidation; MEM-P11 review. [Proposals][memory-proposals], [provenance][memory-provenance] |
| Source authority | Derived reply content rechecks exact Agent, settled matching reservation, current sources, completed reads, final decision outputs and supplied image authority. Withheld, blocked, stale or invalid source chains are denied. | Broader source families and multi-source derivation need explicit eligibility and invalidation contracts. Existing successful reply provenance is not a universal ingestion policy. | MEM-P00, MEM-P01 and MEM-P02. [Provenance][memory-provenance] |
| Memory search | Permission-filtered search of current active, unexpired revisions; normalized exact phrase matching, exact quote offsets and SHA checks. | At most 1,000 visible records are scanned; exceeding the bound raises MEMORY_INDEX_REQUIRED. Queries are at most 120 characters and results at most 20. No embeddings, semantic ranking, hybrid search or graph reasoning. | MEM-P03 hybrid recall and index generations. [Memory search][memory-search] |
| Knowledge retrieval and ingestion | Existing bounded source ingestion, immutable revisions, derived chunks, lifecycle and scoped lexical retrieval; original KNW-01/02/03 have scoped accepted evidence. | Accepted lexical mechanics and federated Task/Knowledge/document search do not establish semantic retrieval, exhaustive corpus coverage or memory federation. | MEM-P02 and MEM-P03 reuse existing owners and benchmark contracts. [P3 cards][tasks-p3], [core ledger][core-progress] |
| Context selection | Up to five Knowledge claims and five memory records, with a combined serialized selection bound of 8,000 bytes. Exact revision, hash, expiry and source access are checked. Preview does not grant model context or execution authority. | Memory selection is explicit. Project memory is rejected by preview_agent_context; automatic memory retrieval/injection is absent. | MEM-P06 context assembly; MEM-P09 scope extension. [Context preview][context-preview] |
| Agent Knowledge policy | Per-Agent Workspace/Project source allowlists. Configured Project sources intersect Workspace sources. An unconfigured Project never inherits automatic attachment. | This governs Knowledge sources, not Agent memory ownership or a general multi-scope memory policy. | MEM-P09 policy composition. [Agent Knowledge policy][agent-knowledge-policy] |
| Conversation compaction | One immutable owner-confirmed selection for an exact unstarted ordinary private conversation message, exact prefix/cutoff SHA, explicit current constraints and an untouched recent tail. Readiness, admission and dispatch reconstruct the same selection; canonical history is preserved. | It is extractive and per-turn. Larger bounded history inspection does not increase provider limits. Model-generated summarization, automatic carryover and broader Project support remain open. | MEM-P06 active context. [M7 status][m7-status], [P4 cards][tasks-p4] |
| Memory Studio | Current visible exact-content, shared-private-source and query relationships; revision timeline and text diff. Bounded to 60 nodes and 120 edges. | The graph explicitly reports no semantic contradiction inference and no execution authority. No semantic entity resolution, temporal fact graph, graph reasoning or approved semantic consolidation. | MEM-P04 temporal graph; MEM-P05 reasoning; MEM-P08 consolidation; MEM-P11 Studio. [Memory Studio][memory-studio] |
| Evaluation and learning | Immutable evaluation suites, exact baseline/candidate bindings, native review and activation fences, structural/synthetic Arena, evaluated Skill improvement staging. | Static/synthetic passes do not establish live quality, semantic memory accuracy, runtime authorization, live shadow/canary or general Agent-authored improvement. | MEM-P08 learning; MEM-P13 integrated acceptance; phase-specific Codex gates. [M7 status][m7-status] |
| Caching and interoperability | Existing runtime, native service-grant and protocol owners provide integration boundaries. | The reviewed memory source does not establish a memory CAG subsystem, provider KV/prefix-cache adapter, semantic response cache or universal memory protocol. These are explicit future capabilities. | MEM-P07 caching; MEM-P10 interoperability. [Context contracts][contracts], [ecosystem cards][ecosystem] |

Memory persistence, RAG, CAG and knowledge-based reasoning are separate capabilities. Existing lexical retrieval can supply retrieved context; it is not evidence that the planned hybrid RAG is complete. An exact relationship inventory is not a schema-grounded reasoning system. A cached application result is not proof of provider prefix/KV caching. Each capability needs its own declared mechanism, source identity, limits and Codex evidence.

## How to read the mapping

Three relationships are intentionally distinct:

1. A related original card supplies a product concept, service owner or integration touchpoint. This alone adds no scheduling prerequisite and supplies no acceptance evidence.
2. An implementation prerequisite is the exact current contract, schema, policy or runtime boundary needed for one assigned memory card. Freeze it at that card's preflight; use the explicit dependencies in the supplemental catalog. Source design and independent work need not wait for an entire milestone.
3. An acceptance prerequisite is executable evidence needed to make a particular claim. For example, live memory use through Task continuation requires that actual continuation path to work and pass relevant checks. It does not prevent designing lifecycle storage, retrieval interfaces or review UX beforehand.

Original card dependencies remain unchanged. The table below does not close, replace, expand or reclassify them. When memory work also completes an original requirement, Codex must record separate criterion-linked evidence in the original ledger before changing its acceptance state.

## Cross-program mapping

The original M0-M9 labels are reporting groups, not a serial scheduling dependency. Their mapping is established by the [original roadmap][program-roadmap]. Core P-phase filenames are a separate historical grouping.

| Original milestone and cards | Relationship to supplemental memory | Implementation prerequisite when that slice starts | Acceptance boundary |
| --- | --- | --- | --- |
| M2: CTX-01; RUN-02/03/04/05/06/07; TOOL-01; A-03/A-06/A-09/A-11 | MEM-P00/P02/P05/P06/P08 integrate with manifests, exact approved work, model admission, bounded tools, Task packets, recovery and harness profiles. | Reuse current scope, context, quote/reservation, call and result-publication contracts. Freeze the particular conversation or Task path being changed. | Every claimed live path needs its own current-source, pause/revocation, budget, replay and recovery proof. No blanket requirement that every M2 card finish before memory design or independent source work. [M2 cards][tasks-p2], [assurance][assurance] |
| M3: KNW-01/02/03, UX-20, ORG-04; E-IDN-02/03 | MEM-P01/P02/P03/P09/P11 reuse source lifecycle, authorized retrieval, member/identity freshness and existing memory discovery UX. | Current actor and Project authority, exact source identities, bounded query/ingestion limits and explicit sharing semantics. | Existing accepted KNW evidence remains valid for its stated scope. It does not accept a new vector index, graph, Agent memory or multi-party sharing policy. Revocation checks must cover each new surface. [P3 cards][tasks-p3], [ecosystem][ecosystem] |
| M4: AUTO-01/02/03/04/05, TOOL-03/04/05, CAP-03, A-12 | MEM-P02/P08/P10/P12 can reuse durable job scheduling, bounded processing and protocol adapters; future multimodal sources reuse managed source/visual identities where applicable. | Select only the actually used scheduler, parser or tool owner. Extraction and reflection must receive normal authority, cost and cancellation controls. | Background memory work cannot imply an approved external effect. Durable execution, parser bounds and any supported modality require their own gates; unsupported adapters stay unavailable. [P4 cards][tasks-p4], [assurance][assurance] |
| M5: E-VER-05/06/07, E-MR-01/02, E-REL-01/02 | MEM-P00/P08/P10/P12 use exact configuration versions, shareable memory/source references, independent review and protected activation. | Freeze policy/index/extractor identity and native resource adapters before adding versioned references or learned Skill changes. | A repository commit, successful evaluation or native merge cannot activate a Skill or restore revoked access. Reference portability does not imply export of private content. [Ecosystem][ecosystem] |
| M6: E-IDN-04, E-MCP-01/02/03/04, E-REG-01/02/03 and relevant E-INT cards | MEM-P10 adds adapters through existing workload identity, native protocol and registry boundaries. | Pin the exact protocol/version/transport, actor audience, supported operation and local policy. Optional adapters cannot become prerequisites for native memory. | Each advertised adapter needs real supported-client evidence and current-scope denial checks. Existing Skill-package portability is not acceptance of memory portability. Remote content remains untrusted. [Ecosystem][ecosystem] |
| M7: CTX-02/03/04, A-15/A-16, E-CI-01/02/03/04/05, E-UX-03, E-GATE-04 | All memory phases extend this product area. MEM-P06 closes broader compaction work; MEM-P02/P08 extend candidate extraction/consolidation; MEM-P11 extends Studio; MEM-P13 uses exact evaluated release evidence. | Reuse existing memory ownership, suite/candidate identity, independent review, dependency-impact and activation services. | Original cards remain unaccepted until their original criteria pass. Supplemental memory evidence must also cover new temporal, semantic, cache and multi-scope behavior. Required failures, skips and NOT_RUN checks cannot be hidden in average quality. [M7 status][m7-status], [P4 cards][tasks-p4], [assurance][assurance], [ecosystem][ecosystem] |
| M8: QA-02/03/04/05/06/07/08, OPS-01/05/06/07/08/09/10, REL-01/02, E-OPS-01/02 | MEM-P01/P07/P10/P12 need restricted roles, provenance, quotas, deletion/retention, observability, durable jobs, migration and restoration. REL-01/02 supply related live compatibility, user acceptance and candidate provenance boundaries for MEM-P13. | Design transaction/idempotency boundaries, worker permissions, cost and capacity accounting, derived-state invalidation and restore policy before production source changes. | Codex must prove restricted PostgreSQL behavior, exact candidate upgrades, interruption/unknown outcomes, denied-source exclusion, deletion closure and restoration without resurrection. Earlier infrastructure acceptance does not automatically cover new tables or workers. [P5 cards][tasks-p5], [ecosystem][ecosystem] |
| M9: REL-03/04, GATE-06, E-GATE-05, A-17 | MEM-P13 assembles the integrated memory candidate, supported capability matrix, source/evidence record and rollout decision. | Freeze exact integrated source, runtime/model/index/configuration identities and supported/deferred scope. | Real applicable acceptance, upgrade/recovery evidence and owner decisions precede any readiness claim. Planning does not authorize production release, main promotion or public publication. [P6 cards][tasks-p6], [assurance][assurance], [ecosystem][ecosystem] |

### Original dependencies most relevant to memory

| Original card | Original explicit dependencies | Preserve in future work |
| --- | --- | --- |
| CTX-02 | FND-02, CTX-01, DEL-01, RUN-07 | Exact source cutoff/producer, current constraints, bounded normal model admission and invalidation. |
| CTX-03 | FND-02, CTX-01, DEL-01, RUN-04 | Owner control, private candidates, exact source and explicit sharing. Its original scope excludes unattended memory writes and Agent-driven shared promotion. |
| CTX-04 | FND-02, CTX-01, RUN-07, DEL-01 | Comparable pinned suites, versions, model/configuration/bounds, independent evaluation and explicit activation. |
| A-15 | CTX-03, KNW-03, UX-20, E-VER-07 | Provenance, timeline, diff, expiry, contradiction and approved consolidation; no extra storage engine without measured need. |
| A-16 | E-CI-01, E-CI-03, CTX-04, A-11 | Matched exact Agent/Skill/Prompt/Model/Harness conditions, bounded simulation and no live effect or self-promotion. |
| E-VER-07 | E-VER-05, E-FND-03, CTX-04 | Shareable references only; forgetting remains effective; no membership/grant reset. |
| E-CI-01 | E-MR-01, CTX-04, QA-01 | Exact candidate-tree evidence; required failed, skipped or incomparable checks block the relevant gate. |
| E-CI-02 | E-CI-01, E-REG-03 | Real dependency closure, mandatory security checks and missing-edge handling. |
| E-CI-03 | E-REL-02, E-CI-01, OPS-08 | Isolated preview, bounded cost, cleanup and no production data/grant leakage. |
| E-CI-04 | E-CI-03, OPS-01 | Stable bounded cohort, stop, comparison and rollback; no duplicate external effect. |
| E-CI-05 | E-CI-02, E-MR-02, CTX-04 | Evidence-backed proposed change, human approval and no self-permission or unattended promotion. |

These dependencies are transcribed from the [P4 cards][tasks-p4], [assurance plan][assurance] and [ecosystem plan][ecosystem]. They are not new acceptance assignments. Any future configurable autonomous private retention needs a separately declared policy and supplemental card; it must not silently redefine CTX-03 or promote model output to trusted/shared memory.

## Integration touchpoints and write coordination

The following paths are existing owner boundaries, not files reserved by this documentation change. New implementation cards must declare their exact write paths and exclusive locks before assignment. Codex test/evidence work and concurrent source work must not overwrite each other's changes.

| Existing owner or boundary | Candidate integration touchpoints | Coordination required |
| --- | --- | --- |
| Memory lifecycle and provenance | apps/api/agentic_company/memory_records.py, memory_summary.py, memory_proposals.py, memory_provenance.py | memory-lifecycle, memory-proposal-contract, derived-summary-schema and exact file locks. Preserve replay, revision CAS, source eligibility, explicit sharing and tombstones. |
| Retrieval and source lifecycle | memory_search.py, knowledge_search.py, knowledge_import_jobs.py, knowledge_lifecycle.py, knowledge_index.py, knowledge_citations.py | knowledge-derived-index, knowledge-ingestion and retrieval-evaluation-suite as applicable. Preserve authorized selection, exact citations and durable source/index publication. |
| Native context and policy | context_preview.py, conversation_context.py, conversation_compaction.py, chat_transcript.py, run_references.py, agent_knowledge_policy.py, task_context_packet.py | conversation-context and exact file/contract locks. Coordinate live context changes with the actual admission/dispatch/publication owners. |
| API, schema and workers | apps/api/agentic_company/main.py, authorized_routes.py, db.py and existing Alembic/worker owners | auth-route-registry and db-schema where required. Allocate migration numbers only after rebasing against the current head; never reserve future integers in parallel plans. |
| Studio and settings UX | apps/web/src/MemoryPanel.tsx, MemoryStudio.tsx, ConversationCompaction.tsx, AssistantContext.tsx, SuggestedKnowledge.tsx and related Agent configuration views | web-knowledge, web-team and exact file locks as applicable. Follow the accepted design and scoped loading/error/forgotten/expired states. |
| Learned procedures and evaluation | skill_improvements.py, skill_eval_suites.py, skills_api.py, existing native evaluation/change/release owners | skill-evaluation-contract and skill-activation as applicable. Keep memory candidates, evaluated Skill revisions and active runtime authority distinct. |

Core ownership and lock requirements come from [AGENTS.md][agents], the [original P3/P4 cards][tasks-p3] and [contracts][contracts]. A touched path does not imply a reservation for an entire subsystem. Broad locks must not prevent independent work unnecessarily.

## Prerequisites for each future implementation slice

Before a card starts, read the exact latest develop, current source owner, active PRs/Codex assignments and original dependencies. Then freeze only the contracts required by that card:

1. Exact actor, Workspace, Project, Agent, Team and purpose semantics supported by the slice; current membership, policy intersection, explicit sharing and visibility of metadata, counts and graph edges.
2. Canonical source and revision identity; extraction/index/model/prompt versions; statement confidence basis; current versus historical validity; full derivation lineage and invalidation behavior.
3. Transaction, optimistic concurrency, request replay and worker-generation boundaries; bounded cost and capacity; interruption and unknown-outcome behavior.
4. Native context and tool boundaries where used; source eligibility at retrieval, admission, provider send and result publication; no authority derived from memory content.
5. Codex acceptance assignments and exact evidence requirements for that slice, including applicable real service, live model, browser and upgrade/recovery proof. Writing the assignment is not executing it.

The plan can be completed now. Independent schema/interface design, retrieval design and UX specification can proceed without declaring all M2 execution work complete. A specific live runtime feature remains unavailable until its actual implementation and acceptance prerequisites are satisfied.

## Non-negotiable continuation rules

- Preserve canonical source revisions and source authority. Summaries, embeddings, graph edges, extracted facts and caches are derived data. Historical evidence is not permission to display revoked content.
- Extend forgetting across derivation closure: queued extraction, late worker publication, summaries, vectors, graph facts, caches, exports, replicas and restore. A stale job or request replay must not recreate forgotten content.
- Treat memory, imported text and model beliefs as data. They cannot grant tools, approve spend, widen scope, override instructions, activate a Skill or authorize external effects.
- Keep factual confidence, user assertion, model inference, contradiction and human approval distinguishable. An entity merge or matching name must not merge private authority domains.
- Use measured retrieval and operational evidence before selecting an additional vector/graph service. Capability planning does not itself justify an engine change; KNW-01 and A-15 retain their measured-need requirements.
- Reuse the native harness for budgets, bounded tools, cancellation, recovery and independent review. The memory program does not introduce a second agent executor or require an external memory vendor.
- Preserve the original 171-card ledgers and all historical evidence. Record supplemental progress separately. Every MEM card remains planned and every MEM-G acceptance remains NOT_RUN until its own work or checks actually occur.

These rules extend the existing [C3, C7 and C9 contracts][contracts] and source provenance behavior. They define future implementation obligations, not claims that all listed protection mechanisms already exist.

## Immutable references

All repository source citations above resolve to the pinned baseline commit. Links to the supplemental roadmap, backlog, catalog and ledger resolve within this planning package and can evolve independently of this historical source inventory.

[baseline]: https://github.com/ehsanasadi72/agentic-company/commit/82919fc2fe9baac09bbced0f62bd57e28556ed50
[agents]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/AGENTS.md
[program-roadmap]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/PROGRAM_ROADMAP.md
[core-progress]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/progress.json
[program-progress]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/program-progress.json
[tasks-index]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/TASKS.md
[tasks-p2]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/tasks-P2.md
[tasks-p3]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/tasks-P3.md
[tasks-p4]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/tasks-P4.md
[tasks-p5]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/tasks-P5.md
[tasks-p6]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/tasks-P6.md
[contracts]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/CONTRACTS.md
[assurance]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/EXECUTION_ASSURANCE.md
[ecosystem]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/ECOSYSTEM_EXTENSION.md
[m7-status]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/docs/plan/M7_IMPLEMENTATION_STATUS.md
[memory-records]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/apps/api/agentic_company/memory_records.py
[memory-summary]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/apps/api/agentic_company/memory_summary.py
[memory-proposals]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/apps/api/agentic_company/memory_proposals.py
[memory-provenance]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/apps/api/agentic_company/memory_provenance.py
[memory-search]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/apps/api/agentic_company/memory_search.py
[memory-studio]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/apps/api/agentic_company/memory_studio.py
[context-preview]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/apps/api/agentic_company/context_preview.py
[agent-knowledge-policy]: https://github.com/ehsanasadi72/agentic-company/blob/82919fc2fe9baac09bbced0f62bd57e28556ed50/apps/api/agentic_company/agent_knowledge_policy.py
