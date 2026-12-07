# Native Memory program

Recorded: **2026-12-07**. Source baseline: [82919fc2fe9baac09bbced0f62bd57e28556ed50](https://github.com/ehsanasadi72/agentic-company/commit/82919fc2fe9baac09bbced0f62bd57e28556ed50).

**Planning complete for future implementation; no new memory implementation or acceptance is claimed.** The owner requested a complete native memory roadmap informed by Hindsight, Mem0, Zep/Graphiti, Letta, Cognee and GBrain, with enough detail for subsequent agents to implement bounded cards. This package records that scope and execution contract in Git.

## Program state

| Measure | Initial value |
| --- | ---: |
| Phases | 14: MEM-P00 through MEM-P13 |
| Development cards | 80, all planned |
| Native target cards | 78 |
| Conditional runtime/vendor compatibility cards | 2, separately tracked |
| Codex validation gates | 14, all planned / NOT_RUN |
| Development started / source integrated / accepted | 0 / 0 / 0 |
| New acceptance evidence | None |

The original M0–M9 program remains **171 cards, 38 accepted (22.2%) at the inspected baseline**; M7 remains **0/12 accepted**. These supplemental cards are a finer work breakdown that overlaps original requirements. Do not add the two denominators, renumber milestones or count this documentation as source implementation. Original ledgers/evidence remain authoritative for their original cards.

## Read and use

| Document | What it provides |
| --- | --- |
| [Roadmap](ROADMAP.md) | Outcomes, phase gates, sequencing, parallel work and first assignments |
| [Architecture](ARCHITECTURE.md) | Native ownership, memory types, storage, scopes, lifecycle, RAG/GraphRAG/KAG-style reasoning and CAG |
| [Implementation contracts](IMPLEMENTATION_CONTRACTS.md) | Verified source touchpoints, proposed DTOs, operation/error semantics, finite initial limits and atomicity |
| [Backlog](BACKLOG.md) | All 80 development cards and 14 Codex gates with dependencies, deliverables and acceptance |
| [Machine-readable catalog](memory-program.json) | Card/phase specifications, ownership, integration pointers and conditional profiles |
| [Progress ledger](memory-progress.json) | Actual future status, Git provenance, evidence and blockers; initially all planned |
| [Agent execution guide](AGENT_EXECUTION_GUIDE.md) | Work-packet template and copy/paste single-card prompt for small/low-cost models |
| [Codex handoff](CODEX_HANDOFF.md) | Per-gate checks, held-out quality protocol, security/deletion races and exact evidence requirements |
| [Baseline and mapping](BASELINE_AND_MAPPING.md) | What exists now, what is missing and how this program relates to M0–M9 |
| [Reference capabilities](REFERENCE_CAPABILITIES.md) | Six-tool comparison, 32 proposed feature families and dated primary sources |

Read an assigned card together with the architecture, common implementation contracts and its current dependency code. The goal is bounded implementation with explicit input/output, authority, failure and acceptance behavior; a later agent should not redesign the memory system from a feature title.

## Phase inventory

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

Phase numbers are grouping/order hints, not a requirement to serialize all work. Card dependencies are authoritative for source scheduling. UI, quota, authorization and telemetry work start alongside their first backend slice; their final phase gates cover the complete supported scope.

## Decisions fixed by this plan

1. Agentic Company owns memory and reuses its native harness. Memory data never grants tools, changes approvals, expands a budget or activates a Skill.
2. Reuse existing records, revisions, source checks, context manifests and reviewed proposals. Extend partial native functionality instead of replacing it with a vendor SDK.
3. Keep the existing relational transaction boundary first. Embedding/graph backends are selected through measured need; no extra storage server is a mandatory prerequisite.
4. Provide lexical/keyless usefulness, hybrid retrieval, typed temporal knowledge, bounded reasoning, active/session memory, inspected compaction and governed learning as coordinated layers.
5. Default to private/manual capture. Suggestions, automatic private retention, reflection, consolidation, provider caching and shared publication require their explicit applicable policies.
6. Track actual generation inputs, not only displayed citations. Revocation/erasure invalidates derived artifacts, graph/index entries and caches; a separately durable current journal fences restores.
7. Treat Markdown/Git interchange, machine-readable exports and full backups as distinct. Optional external adapters must state edition/version and loss of semantics.
8. ChatGPT owns future source development and Git integration. Codex owns test code, validators, migrations verification, builds, browser checks, isolated deployment/recovery and acceptance.

## Scope and completion

The target incorporates documented useful patterns, not an unlimited promise to clone every future vendor feature or match every hosted edition. The native target is independent of third-party services. MEM-07-04 (actual KV-runtime profile) and MEM-10-05 (external compatibility adapters) are conditional integrations, with separate evidence per supported profile. An unavailable profile is not a pass and remains visibly open; it does not prevent useful native memory from being implemented.

A native release claim requires all applicable native cards and phase gates, real source-bound evidence, documentation and known limits. A claim of complete support for the broader 80-card target also requires the declared conditional capabilities to be implemented and accepted. Neither release nor production activation is authorized by this planning request.

No CLI, validators, migrations, tests or production features are implemented in this documentation change. Do not run original program tooling expecting it to discover this supplemental catalog automatically. Future tooling integration, if needed, must preserve both catalogs and explicit denominator semantics.
