# E-GATE-00 — Foundation extension freeze

Status: M0 exit gate definition. This gate is complete only when its listed predecessor cards have exact accepted evidence and the program validator reports no dependency cycle or ledger drift.

## Frozen M0 extension scope

The M0 extension adds five cards to the 100-card core program and two execution-assurance cards:

- E-FND-01: authoritative resource/revision inventory.
- E-FND-02: typed resource, revision, commit, ref and release contract.
- E-FND-03: identity, authority and protocol security contract.
- E-FND-04: version-control design journeys on the existing reference.
- E-GATE-00: this freeze and dependency/evidence check.
- A-01: mission contract and evidence semantics.
- A-02: enforceable company constitution.

No M0 card authorizes a second executor, a new external runtime, a Git server dependency, credential export, automatic promotion or a production Git bridge.

## Dependency and ownership rules

- E-FND-01 owns the source/migration inventory; E-FND-02 owns typed resource/ref/commit semantics; E-FND-03 owns identity/authority boundaries; E-FND-04 owns the design journeys. Their implementation briefs reserve distinct documentation paths.
- A-01 owns mission/criterion/evidence vocabulary. A-02 consumes A-01 and E-FND-03 and owns the trusted policy evaluator; it does not own mission contract persistence (A-03 is M2).
- FND-05 owns same-fixture visual acceptance of the existing workspace reference; E-FND-04 depends on that design authority and must not redefine Home/Work/Mission.
- GATE-00 is the original core foundation gate. E-GATE-00 depends on GATE-00 and the E-FND cards; it cannot make an incomplete predecessor pass by relabeling its status.
- All new cards use program-progress.json; the original 100 cards retain their exact historical entries in progress.json.

## Required validation

1. program.json contains each card exactly once in one M0-M9 milestone.
2. Every new card has a unique ID, named owner, explicit dependencies, gates, acceptance and failure cases.
3. The dependency graph is acyclic and every dependency resolves.
4. Every in-progress card has a branch, commit and scoped owner; every done card has a qualifying evidence receipt bound to its exact commit and gate.
5. No secret values, private conversation bodies or credentials appear in extension contracts or versioned exports.
6. Original core card statuses and source IDs are unchanged by extension bookkeeping.
7. Strict docs and program-plan validation pass on the same commit.

## Exit decision

E-GATE-00 is accepted only after E-FND-02, E-FND-03, E-FND-04, GATE-00 and both assurance cards A-01/A-02 have their own acceptance receipts. A design brief or a successful docs build does not substitute for API/scope tests required by A-02.
