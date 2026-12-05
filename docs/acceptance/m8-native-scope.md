# Native authorization scope evidence

[PR #98](https://github.com/ehsanasadi72/agentic-company/pull/98) starts at develop `b28c0d526ba291c652f725f6daa41916fd594ae5`. QA-04 remains in progress.

| Scope | Source and observation |
|---|---|
| Private Runs, Project access and reconnect | At `dac0851226f14447744b5acbafdeff85b2a0c73c`, the matrix passed on SQLite and a fresh PostgreSQL 17 database as the restricted API process role. It exercised the owner, separate viewer/editor/reviewer, administrator, a second Workspace and Project, private history and trace, AG-UI reconnect cursors, and access after Project executor revocation. |
| Derived artifact scope | At the same source, the matrix verified a shared artifact before and after revocation through download, citation and export. Cross-Workspace requests did not reverse the visibility decision. |
| Broader scope baseline | 28 selected existing security, readiness, artifact and Run projection tests passed at `08c55b51f22b8aa6ce94f0218b1de8b1172720f5`. |
| Narrow browser | Projects, Goals, Knowledge and Memory each cleared their prior records after a read failure. The browser reported zero stale rows, writes or page errors at 390 × 844. Capture code `56e26ab9ad4024d9e6af1f2bb9a71d52cd3111ab` ran against the synthetic packaged application `2deaf4d36d52b7d0078b8a98737c00302773f88f`. The inspected API modules, Web source and Web package lock are identical across those two sources. |

Run the request matrix from the exact checkout.

```sh
python -m pytest -q apps/api/tests/test_native_scope_matrix.py
```

The PostgreSQL run used a new loopback database, the packaged Alembic head `0137_signed_skill_packages` and the normal role provisioning path. The browser captures remain in the local acceptance directory. The report fingerprint is `b22773b7a25faa8dbed9d214db055934dd35c8a0e003f48a255eb127c08d174c`.
