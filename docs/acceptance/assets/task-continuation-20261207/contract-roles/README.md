# Contract and team-role validation on PRs #148 and #149

On integrated production commit `68f8423416ec81d581cfc3e6ba57b7b7ed39dce5`, the three unchanged regression selectors stopped during collection on both SQLite and restricted PostgreSQL. Reproduce the startup defect with `python -m py_compile apps/api/agentic_company/task_native_admission.py`. At line 685 the statement following the `if` at line 684 is not indented. This prevents the API application, including the Mission and Agent routes, from loading. No API assertions or application-level security gates passed on this candidate.

| Suite | SQLite | Restricted PostgreSQL |
| --- | --- | --- |
| Unchanged A-04 coverage, role readiness and native role presets | 10 blocked, 3 collection errors | 10 blocked, 3 collection errors |
| Explicit contract ranges and destination-scoped Skill setup predicates | 9 passed | 9 passed |
| New API readiness and Skill setup integration tests | 5 blocked, 1 collection error | 5 blocked, 1 collection error |

Eight passing cases per invocation exercise the same deterministic in-process contract function. The ninth actually reads and writes the selected database and checks a missing, foreign-only, inactive, active and digest-corrupt Skill. The restricted database uses the API role for this check. Directly invoking these predicates provides no evidence of route authorization, atomic rejection or end-to-end template behavior. No tests reported a skip.

The predicate rejects conflicting explicit mandatory cardinality constraints on the same supported final-output noun. Optional clauses, unrelated nouns, conditional language and negated requirements do not trigger this rule. Arbitrary semantic contradictions remain outside its grammar. Existing Task pins, racing successor/source changes, exact approval, and unchanged DAG checks still need API-level evidence. Runtime model eligibility, digest-bound template apply, reapply after manual edits, concurrent upgrades and portable import also remain unverified here. Keep A-04 and ORG-01 open.

[Machine-readable results](results.json) include exact test-input SHAs and trees, commands, normalized outcomes and hashes of the original JUnit and command logs. The original selectors are byte-identical to their source at the integrated candidate. Historical failure receipts remain in their original directories.
