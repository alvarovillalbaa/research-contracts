# FND-01 release verification

The first conformance run at implementation commit `35eecf7` detected all 30
invalid cases, accepted all 11 valid cases, and recorded no execution failures.
The original frozen corpus and all outcomes remain in experiments/ and reports/.
See the [method report](../../../../reports/method-report.md) for interpretation.

Development verification: 12 T2 unittest checks passed, both public-contract
consumers ran successfully, and `git diff --check` passed. The two spaces in
the original Markdown snapshot are intentional hard line breaks and are
preserved by a source-specific whitespace attribute.

The [clean-export receipt](clean-export.json) records a subsequent isolated,
gitless export check: all 12 tests, both consumers, the CLI and a deterministic
replay of both pipelines on all 41 cases. It verifies frozen file digests and
matches each replay's rejection and error codes to the original study. This
is replay evidence, not an additional independent study or an enlarged sample.
The receipt records source hashes and the exact interpreter/dependency versions.

The release reuses an installed Python environment read-only. The export check
runs with Python isolated mode and imports this package only from the exported
tree, with sockets disabled. It creates and removes only small temporary source
copies and synthetic case files. No dependency environment, app build, database
or large worktree was created. Storage Guard reported 14.0 GiB free versus
34.0 GiB required for an ordinary install. Fresh dependency installation and a
fresh virtualenv were consequently not attempted.

Distribution is a local Git tag `v0.1.0` plus a bounded source archive in dist/.
It contains the installable pyproject, source, schema resources, fixtures,
consumer examples, frozen study, outcomes and verification scripts. Archive
SHA-256 and final commit are recorded beside it. No license or public package
registry publication is implied.

Remote publication was unavailable: `gh auth status` reported failed connection
and authentication; listing repositories could not connect to api.github.com.
The GitHub app connection could read the user profile and returned 404 for the
proposed repository, but exposes no repository-creation tool. No PR or hosted CI
was created. All unrelated workspace projects remain unchanged.

| Spec requirement/gate | Evidence |
|---|---|
| R01 / G1, seven contracts and evidence classes | Immutable schemas, positive/negative fixtures, test_published_contracts_and_corrupt_examples, test_evidence_classes_are_not_truth_claims |
| R02, rights/split lineage | Dataset fixtures, split tests and frozen cases S02/M07/M08/M22/V10 |
| R03, immutable experiments | Digests/config refs, protocol bindings, mutable-version rejection and bundle associations |
| R04, denominators/metric semantics | Arithmetic tests, frozen M12–M14/M20/M23 and AI-01 ledger consumer |
| R05, decisions/budgets/traces | Bundle identity checks, frozen M16–M19 and trace tests |
| R06 / G3, offline/path/integrity | Network-disabled tests, bad digest, traversal and symlink fixtures |
| R07 / G2, unrelated consumers | EN-03 and AI-01 examples authored through public schema/API only |
| R08, migration policy | W/kW fixtures, numerical conversion test and explicit unsupported-version rejection |
| G4, frozen conformance outcomes | Commit 2141c2f, freeze.json, first complete conformance.json and method report |
| G5, released runnable package | Local tag/source archive; isolated exported-package receipt with documented existing dependencies |

Remaining limits: the clean export is not a fresh dependency install, consumers
are local agent demonstrations rather than external users, and the fixed
synthetic corpus supports no empirical population rate. Validation checks
interchange semantics, not truth, physical feasibility or rights authorization.
