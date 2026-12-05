# Native authorization scope evidence

[PR #98](https://github.com/ehsanasadi72/agentic-company/pull/98) starts at develop `b28c0d526ba291c652f725f6daa41916fd594ae5`. QA-04 remains in progress.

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

The full route/action inventory and persisted stale-tab recovery after a Workspace switch still need evidence for this card.
