# M6 offline development candidate — registry primitives

## Provenance and integration status

Prepared 2026-12-04 from the recovered historical source bundle at `07b73469bec07a350719c38d5da3618d2eab538b`. The last reported online develop checkpoint is `e4f50b0e9b7ccb1ffe0f8174e73e1a514013c4f5`, with PRs 66–68 reportedly merged. The GitHub connector returned an internal error; the current head, current contents, merge ancestry and branches were not verified. This document and the two new modules are an isolated offline candidate, not a coordinated task assignment or a merge into develop. Do not replace the remote branch with the historical bundle.

Only additive files are included to minimize conflict with later implementation. Before integration, retrieve the exact current develop, review existing registry/version/release/identity APIs and duplicate work, then port only missing behavior from this candidate into a focused branch based on that SHA. Do not advance either progress ledger from these primitives alone.

## Implemented source in this candidate

| Card | New code | Remaining development |
| --- | --- | --- |
| E-REG-01 | `m6_registry_contracts.py`: typed metadata, stable namespaced identities, exact version and digest pins, workspace-scoped resolution over preauthorized records | Connect to native Agent, Skill, Blueprint revision and release stores; authorize scoped list/get; enforce visibility and persistence |
| E-REG-02 | `m6_skill_archive.py`: native ZIP package interchange, deterministic canonical manifest, file digests, size and path limits, duplicate, device-name, symlink, encrypted entry and unsupported ZIP metadata rejection, in-memory quarantine | Connect to authorized import/export; persistent quarantine, asset and license review; standard Agent Skills frontmatter import, selected native instruction projection and reviewed activation |
| E-REG-03 | `m6_registry_contracts.py`: exact dependency graph resolution, conflict and cycle rejection, bounded deterministic lock; digest-bound upgrade preview and reverse dependency impact | Connect to reviewed installation, native config revision and authoritative release comparison; optional upstream MCP metadata import; actual grant checks |

The upgrade preview binds Workspace, before/after roots and exact pins, and the union of resolved dependency edges. It reports added, removed and replaced pins and conservative reverse-dependency impact. It is neither a grant nor an installation receipt. The native transaction must recompute it from current trusted release state and recheck approval.

The package format is `agentic-company.skill.v1`, not a claim of complete upstream Agent Skills conformance. It contains root `SKILL.md`, a canonical `manifest.json`, and bounded optional assets, references and scripts. The manifest digest pins each file hash; the manifest itself is unsigned. All imports remain quarantined. Scripts are inert bytes, not executable tools. The archive functions do not read or write filesystem paths, access the network, install packages or authorize operations. Callers must supply approved bytes and reviewed metadata, store quarantine outside activation, and enforce native authorization, quotas, secret review and lifecycle. Path restrictions are not a content secret scanner. Registry dependency resolution operates on records already selected by trusted native authorization and is not itself an authorization decision.

## M6 card inventory (development is not complete)

| Card | Scope | Candidate status |
| --- | --- | --- |
| E-REG-01 | Scoped typed native registry | Partial primitives |
| E-REG-02 | Portable Skill packages | Partial primitives |
| E-REG-03 | Reviewed install/upgrade and dependency impact | Partial primitives |
| E-MCP-01 | Scoped MCP client, negotiation, sessions and receipts | Not assessed at current head |
| E-MCP-02 | Native inbound MCP server | Not assessed at current head |
| E-MCP-03 | Private virtual MCP gateway | Not assessed at current head |
| E-MCP-04 | Reviewed staged operation and external write | Not assessed at current head |
| E-INT-01 | A2A server and native task/artifact mapping | Not assessed at current head |
| E-INT-02 | A2A peer client/federation | Not assessed at current head |
| E-INT-03 | Agent Client Protocol adapter | Not assessed at current head |
| E-INT-04 | AG-UI authorized stream | Not assessed at current head |
| E-INT-05 | Safe A2UI forms | Not assessed at current head |
| E-INT-06 | OpenAPI import and CloudEvents | Not assessed at current head |
| E-OPT-01 | OASF/AGNTCY/SPIFFE discovery decision | Not assessed at current head |
| E-OPT-02 | Conditional UCP/AP2 discovery decision | Not assessed at current head |
| A-13 | Sandboxed MCP Apps | Not assessed at current head |
| A-14 | Protocol Studio | Not assessed at current head |
| E-GATE-03 | Interoperability acceptance | Codex acceptance pending; no evidence claimed |

## Codex handoff after native integration

No test, build, deployment or validation command has been executed for this candidate. The following are planned verification requirements, not results:

- Registry: cross-workspace records, hidden and revoked metadata, missing exact pins, digest substitutions, duplicates, version conflicts, cycles, depth and record limits, deterministic dependency-first ordering, root-only changes, install/remove/replace previews, reverse-dependency closure, missing historical pins, stable preview digest under input ordering, changed graph/roots/Workspace changing the digest and stale-preview rejection in the native transaction.
- Skill package: deterministic export/import, canonical manifest and per-file hash roundtrip, trusted expected digest mismatch, invalid UTF-8, extra or missing files, duplicate JSON keys, traversal, case collisions, file/directory conflict, Windows device names, symlink, encrypted entries, archive or entry comments and extra fields, malformed ZIP, oversized and compressed-bomb payloads. No extraction, script execution, implicit grant or activation. Verify authorized export and quarantine lifecycle with synthetic data only.
- API/DB: authorized browse/installation scope, persistence, concurrent upgrade/install, release lock correctness, revocation and activation independence. Test against exact candidate and PostgreSQL.
- Protocols: the original M6 card acceptance matrices remain authoritative. Real peer/client and identity integration, denial cases, receipt provenance, safe UI and protected staging require independently captured evidence. No optional protocol is enabled by metadata alone.

Record the actual integrated SHA, gate results, failed cases and evidence paths in the existing implementation and acceptance ledgers. Update README, changelog and roadmap from the integrated code, not from the offline candidate. Tests, builds, deployment and acceptance execution remain Codex responsibilities.

See [offline source and branch review](M6_OFFLINE_REVIEW.md) for the historical branch reconciliation, handoff and exact integration boundary.
