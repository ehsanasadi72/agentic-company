# A-04 plan approval regression

Checked production baseline `b383cf1ba8d6bbccdbb92e4120bd89a2d0f8afc5`. The final test revision `3dd39b549bf1b2d2ab9938f176f8466a36e09c89` produced one pass and one failure on each engine, with zero skipped. A-04 remains open. See [exact selector results and JUnit digests](results.json).

The fixture uses the existing native Mission plan setup and the ordinary local-operator API. PostgreSQL uses a disposable, freshly migrated PostgreSQL 17 instance and the restricted API role. There is no model dispatch.

| Scenario | Observed result |
|---|---|
| Add the third edge to a three-Task dependency cycle. Seed the already-cyclic graph directly in the disposable fixture, then submit complete coverage and approve through the API. | Both the last edge and the later approval return 409. Contract stays draft. All three Task records compare equal before/after approval. |
| Create a draft with two mandatory requirements for the same final delivery, one requiring exactly one attachment, the other requiring exactly zero. Cover both with separate checks and the same pending Task. Submit the first ordinary approval. | API returned 200, contract readback was approved, and Task readback had contract revision 1. No clarification, revised contract, or separate conflict resolution occurred. |

The initial test revision used the create response to read the full contract and failed before approval on both engines. Corrected the harness to GET the contract inventory and verify its digest against the create response. The final failing assertion is the observed unresolved conflict, not a harness exception.

Reproduce from the tested repository root with API dependencies and PostgreSQL test tools installed:

```sh
casefile=docs/acceptance/assets/compact-thread-20261207/a04/test_plan_coverage.py
PYTHONPATH=apps/api:scripts:apps/api/tests python -m pytest -q "$casefile"
PYTHONPATH=apps/api:scripts python docs/acceptance/assets/contract-input-20261207/rehearse_postgres.py /tmp/a04.xml "$casefile"
```

Production entry points are `MissionContract.unique_and_linked`, `_validate_coverage` and the approval route in `apps/api/agentic_company/mission_contracts.py`. The written rejection case covers a specific reproducible contradiction. It neither assumes arbitrary natural-language contradiction detection nor specifies the implementation of clarification. Keep the case failing until approval actually requires the conflict to be resolved.
