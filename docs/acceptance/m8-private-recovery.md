# Isolated private-server recovery evidence

[PR #97](https://github.com/ehsanasadi72/agentic-company/pull/97) starts at develop `b28c0d526ba291c652f725f6daa41916fd594ae5`. The Local rehearsal used `01a2495011ba59442535325e7076019cf40f2a3c` (tree `7f7fdf420a87e2f6f6a6e5a5e640f0f73d6fccd5`), with separately generated source and restore stacks and thirteen restricted database roles. Both stacks used the same API, Web and PostgreSQL images. The default pinned Node builder resolved and build succeeded.

```sh
python3.12 scripts/smoke_private_server.py --confirm DISPOSABLE_LOCAL --isolated-roles --capacity \
  --report .local/private-server-recovery.json
```

| Check | Observed result |
|---|---|
| Startup and isolation | Fresh server installation succeeded with scoped identity checks and restricted process roles. |
| Recovery data | PostgreSQL schema `0137_signed_skill_packages` and the complete selected Workspace rows matched. The binary workspace artifact and its link matched the original bytes. |
| Effect recovery | The interrupted edit remained reconciled with unknown attribution and one attempt. Retry returned 409. The separate applied edit also survived. |
| Session and scope recovery | Old sessions failed after restore. A fresh synthetic viewer could not retrieve the private source and the authorized editor could. |
| Restore refusal | The real restore rejected a populated destination. The deployment test suite also covered the wrong revision, corrupt archive, paused and restarting applications, and missing confirmation. |
| Watch and capacity | The watcher reported API failure and recovery. The expired planner claim recovered. With 16 parallel clients, 24 duplicate writes, 24 distinct writes and 96 reads produced 25 durable Tasks and 25 creation events. |
| Timings | Quiesced backup 19.56 s, empty restore 10.52 s, restored startup and smoke 44.85 s. Read p95 4,441.2 ms in this local rehearsal. |
| Focused host scripts | 66 tests passed at the same source revision. |

| Fingerprint | SHA-256 |
|---|---|
| Local sanitized receipt | `b35759b282ed710c52dba92ea69f5d35e9b717ff8f9a8095086adbb8c00c44d1` |
| Focused JUnit | `5e2f88291211213f66427eacf806b44f568a837f5eb7a4357d911438788fbe99` |
| PostgreSQL dump | `28330fb03fa531e98cd4a900c3944a646eaa301c81cebdc88fe29e7011f67e43` |
| Workspace archive | `470eb5edea7b8a6151cba6ff16949a0f88c4a36482254627a1ed98f539e08a6a` |
| Matched Workspace rows | `5be68c7a4213b2e1ee10c9f422f7497e80b569a8e3381249153f11ffe50f785b` |
| Verified binary workspace artifact | `fbbab289f7f94b25736c58be46a994c441fd02552cc6022352e3d86d2fab7c83` |
| Recovered edit text | `6500cdfb12fa01e2615be36d64f4d8615c9e03325c9ae1f62f42a3a8897efb1c` |
| Applied edit text | `0322ee82ae90fb29a3474be0b9e22813c36c40262f0c9d47ce38be58c481e1bd` |

The package IDs are API `sha256:079a96fa0c7531b7a176395711f4451ce40a6f017f25d06cbeb65eba15e858d6`, Web `sha256:3de27c2761eb78c508d9d65d84ca979fecd042f48eeffab158e5a168201c426c` and PostgreSQL `sha256:fa7e2700e906190f900a3c9d47e87f9032cfa38b60d9ac25129a357f85c2da8c`. Both ends recorded those IDs. The two edit fingerprints describe verified text. Live IdP, TLS, model and supported-host acceptance remain open.

The first hosted attempt stopped at registry rate limiting while pulling PostgreSQL. The rerun passed the full isolated rehearsal from merge checkout `7ae64c4b38cd2b02b2b250595953cec1205d2b0e`, which has the identical tested tree. The retained archive digest is `sha256:a9c3776638b8e1a7d2ad19a2194449407102b8f423c93e198168481711b9a37d`. [Hosted rehearsal receipt](https://github.com/ehsanasadi72/agentic-company/actions/runs/47579517404/artifacts/15958352012)
