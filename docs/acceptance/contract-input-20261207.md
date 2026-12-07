# Contract and Task input validation

The tested revision was `99a794206f76410f2ef0449f8337244c71900748`, based on develop `49f04377e4c7496cbccfa1bcce85a602fbca26d0`. It includes #133, #134 and the concurrent planning update in #135. [Per-test IDs, source trees, outcomes and raw JUnit digests](assets/contract-input-20261207/checks.json).

| Execution | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| SQLite API, recovery, functional QA and built desktop/mobile Work | 61 | 0 | 0 |
| Disposable PostgreSQL 17, migration through 0140, restricted role API and worker tests | 54 | 1 | 0 |
| Earlier PostgreSQL run at ed48da4 | 17 | 1 | 0 |

**A-03.** The original missing-source case now rejects. Concurrent contract approval and Knowledge replacement raised SQLSTATE 40P01 on two PostgreSQL runs. Run the checked-in rehearsal below and inspect `test_invalid_successor_preserves_approved_contract_and_task[replace-race]`. The conflicting paths acquire the Workspace and Knowledge locks in different orders in `mission_contracts.py`, `contract_sources.py`, `knowledge_sources.py` and `workspace_lifecycle.py` under `apps/api/agentic_company/`. The case expects a serialized outcome. [Production-owner report #137](https://github.com/ehsanasadi72/agentic-company/issues/137).

**DEL-03.** SQLite exercised a signed independent functional QA receipt through the consumer Task readiness API. Changing the trusted revision made that same receipt stale. Both engines verified typed evidence separation and unknown-result rejection. The PostgreSQL run did not execute the full signed functional fixture. The three canonical gate receipts specify their individual selectors.

**RUN-04/05/06.** Both engines verified immutable question origin, legacy receipt handling, actor/generation changes, typed answer checks, explicit new-attempt admission, concurrent replay, bounded repeated questions, continuation settlement and checkpoint rejection. The built chat linked to the exact Task; desktop and mobile exercised quote and explicit confirmation. Mobile also checked authority refresh. The broader RUN-04 matrix still needs a mapped receipt for independent review of the answered attempt and comprehensive envelope-change and rollback checks. RUN-05 and RUN-06 retain their predecessor gates. Same-attempt Task resume was outside this implementation.

## Reproduction

From an isolated checkout with the repository API development dependencies, Node 24, built web assets and Playwright Chromium installed, run the collected SQLite selectors in the JSON inventory:

```bash
PYTHONPATH=apps/api:apps/api/tests:scripts python -m pytest -q $(jq -r '.sqlite.checks[].id' docs/acceptance/assets/contract-input-20261207/checks.json)
python docs/acceptance/assets/contract-input-20261207/rehearse_postgres.py /tmp/contract-input-postgres.xml
```

The PostgreSQL rehearsal provisions the restricted roles in its disposable database. Its schema-owner URL is only for test setup and fault injection. Web tests passed 19/19 with Node 24.21.0 and the Vite production build succeeded. Earlier setup attempts encountered an unsupported Node 20 TypeScript loader, an offline dependency cache miss, missing pytest-xdist and a missing disposable fault-injection owner URL. These attempts do not count as passing evidence. Prior milestone evidence is retained in the [integrated report](final-integrated-20261206.md). The [candidate CI](https://github.com/ehsanasadi72/agentic-company/actions/runs/47756387450) and [PR review](https://github.com/ehsanasadi72/agentic-company/pull/136) are tracked separately.
