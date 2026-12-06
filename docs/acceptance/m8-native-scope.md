# Native authorization scope evidence

[PR #98](https://github.com/ehsanasadi72/agentic-company/pull/98) begins at develop `b28c0d526ba291c652f725f6daa41916fd594ae5`. [PR #100](https://github.com/ehsanasadi72/agentic-company/pull/100) extends the route and browser checks.

| Scope | Source and observation |
|---|---|
| Private Runs, Project access and reconnect | At `46dad97ce1a017fa7014cdaa3e8dc1cb8edee7e2`, two cases passed on SQLite and two passed on a fresh PostgreSQL 17 database, with zero failures or skips on both. The matrix exercised the owner, separate viewer/editor/reviewer, administrator, a second Workspace, two Projects in the same Workspace, private history, trace, AG-UI reconnect and Project revocation. A valid Run in the second Project remained visible to its owner after first-Project revocation, and substitutions of its turn, Run and cursor were rejected in the original conversation. |
| Derived artifact scope | At the same source, the matrix verified a shared artifact before and after revocation through download, citation and export. Cross-Workspace requests did not reverse the visibility decision. |
| Broader scope baseline | 28 selected existing security, readiness, artifact and Run projection tests passed at `08c55b51f22b8aa6ce94f0218b1de8b1172720f5`. |
| Narrow browser | Projects, Goals, Knowledge and Memory each cleared their prior records after a read failure. The browser reported zero stale rows, writes or page errors at 390 × 844. Capture code `46dad97ce1a017fa7014cdaa3e8dc1cb8edee7e2` ran against the production Web build of `2deaf4d36d52b7d0078b8a98737c00302773f88f` with synthetic GET responses. The inspected API modules, Web source and Web package lock are identical across those sources. |

Run the request matrix from the exact checkout.

```sh
python -m pytest -q apps/api/tests/test_native_scope_matrix.py
```

The PostgreSQL run used a new loopback database, the packaged Alembic head `0137_signed_skill_packages` and the normal role provisioning path. The test verifies the PostgreSQL dialect and current API process identity. SQLite JUnit SHA-256 is `c7dd9567bd462acd0166ec7ca0a0aaafc6cb955e223c23aa80d8ba456c2e4a48`. PostgreSQL JUnit SHA-256 is `d3ea2ce74568eee51f153f55a5f19420737ab0f11cac4a7e862248e48129b088`.

The browser captured only the affected panels on a synthetic Workspace against a loopback preview. Off-origin requests and writes were blocked. Captures had mode `0600` in a `0700` directory. The local browser report SHA-256 is `6d2eb80413e535b18eda876ab8e095720a376b82b511e821f37db95a4cbeb517`.

## Route policy and stale state follow-up

The route matrix on `bc41e613c4ac2ba7a25f5e7102a8ada1297fd568` verified central authorization over 408 registered Workspace method/path combinations. SQLite and the restricted PostgreSQL API role each returned the exact permission denial for all 1,448 disallowed requests.

| Caller | Denials in each database |
|---|---:|
| Workspace viewer | 262 |
| Workspace editor | 136 |
| Workspace reviewer | 234 |
| Revoked editor | 408 |
| Administrator of a different Workspace | 408 |

Five focused SQLite cases and three restricted PostgreSQL cases passed without skips. The route matrix verifies enforcement of the registered role rules. Positive private object access, peer Project substitution and artifact revocation have their own cases. A separate restricted PostgreSQL case rejected replay of revoked content through later model history. The SQLite continuation and replay group recorded four passes and skipped the PostgreSQL-only case, which the separate restricted run executed.

| Request test receipt | SHA-256 |
|---|---|
| SQLite scope matrix | `953f80c3395a646edf96c4bc41535f22851a1de28032884b7944aeb00493ca24` |
| PostgreSQL scope matrix | `72e362d9e7237bfdfc95f21294d5900f85981339bd18ecf5fd14db56462d5c75` |
| Separate PostgreSQL replay | `6cb2cdd374a5ce47facb00d0ef67d00017685d4d7a814def9eb9b36a0c21c7a3` |
| SQLite continuation and replay | `770ac5aece07f58e2b85ff3e558d04144ce6e1731b6daac132e1486fbc8ed26a` |

The final request run at `b6f45e6590653ab515a048c023e9c55cff538d71` passed five SQLite and four restricted PostgreSQL cases with no skips, including revoked history replay in PostgreSQL. The SQLite receipt SHA-256 is `e14b6d7d79b3c560b675f007e4103b2d0cae433aa6abfaab94da25f0693f7a30`. The PostgreSQL receipt SHA-256 is `549a3af5d02db155147951e9c8abdcfe30fe16e064c121903f1b9967ce8df09f`.

The Web build at that source passed 139 unit checks. The browser build at `b9f4c226173eb9c6a72ec0f700cd777382ec0b95` adds a wait for the exact delayed fixture response to finish. In the 390 × 844 Chromium fixture, all four scoped lists hid past results on 503. Memory showed the empty state after the successful empty refresh and discarded an open note and a delayed detail response. [Browser report](assets/native-scope/report.json) · [Projects panel](assets/native-scope/projects-unavailable.png) · [Goals panel](assets/native-scope/goals-unavailable.png) · [Knowledge panel](assets/native-scope/knowledge-unavailable.png) · [Memory panel](assets/native-scope/memory-unavailable.png)

A separate read-only mobile journey used real records in the packaged Local build of `2deaf4d36d52b7d0078b8a98737c00302773f88f`. After the operator switched between two synthetic Workspaces, the previous Task title disappeared. Substituting its ID into the new Workspace URL returned 404 without displaying the stale Task. [Persisted browser result](assets/native-scope/persisted-switch.json)
