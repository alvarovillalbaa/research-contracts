# FND-01 interoperability method report

Last updated: 2026-10-28

The v0.1.0 release implements all seven portable evidence contracts with an
offline validator and public CLI. In its first frozen synthetic study, structure
checking detected 8/30 seeded defects; combined semantic and local integrity
checking detected 30/30. Both accepted all 11 registered valid cases. These are
counts on a fixed diagnostic corpus, not population detection estimates.

The question was whether explicit interchange invariants catch consequential
integration mistakes that valid JSON structure permits. The intervention added
unit/time declarations, identity and split consistency, denominator accounting,
raw-byte integrity, confined paths, budgets and trace ordering to Draft 2020-12
validation. Complete hypotheses, outcomes, stopping rules, resource ceilings,
grouping and analysis choices were frozen in
[protocol.json](../experiments/protocol.json) before the first outcome analysis.

The corpus author was a separate agent that used public schemas and source
fixtures without inspecting or executing the validator implementation. That
separation is within this development session; it is not human review, external
replication or a blinded manual study. The ten pristine source snapshots and
41 case definitions were frozen at commit
`2141c2f71f74566f93b913213c56b186e2415b64`, with file digests in
[freeze.json](../experiments/freeze.json). Twelve development tests and the
original examples were used for implementation work, separately from this
held-out corpus.

The first conformance run used implementation commit
`35eecf7971b98b099d61cb5157974f1bee92b39d` from a clean worktree.
The full [run ledger](conformance.json) retains every case, exact errors,
execution exceptions, per-family accounting and elapsed times. There were no
exclusions, retries, false rejections, missed registered defects or execution
failures. All 30 combined rejections had nonempty codes and messages with field
path strings. The exact paired result was 8 detected by both methods, 22 by
combined checking alone, zero by structure checking alone, and zero by neither.
The intended defect and observed error codes were inspected case by case.

| Defect family | Invalid cases | Structure detected | Combined detected |
|---|---:|---:|---:|
| structure | 6 | 6 | 6 |
| rights | 1 | 1 | 1 |
| unit | 2 | 0 | 2 |
| chronology | 2 | 0 | 2 |
| provenance | 2 | 0 | 2 |
| path | 4 | 0 | 4 |
| split | 3 | 1 | 3 |
| identity | 4 | 0 | 4 |
| denominator | 3 | 0 | 3 |
| budget | 1 | 0 | 1 |
| trace | 2 | 0 | 2 |

The observed paired gain is 22/30 (73.3 percentage points) within this corpus.
No confidence interval or p-value is reported: variants share source artifacts
and defect families, and the deterministic convenience corpus is not a random
sample from an integration population. Per-family counts and individual records
are the evidence. The fixed execution order and duplicate integrity calls in
the combined study pipeline make timings descriptive only; no speed claim is
made. No documentation-only/manual comparison was performed.

Two independently authored [consumer demonstrations](../examples/README.md)
used only the public contract API and their own domain checks. The EN-03 consumer
verified a synthetic site-bus artifact, checked balance and integrated four
intervals to 4.0 kWh. The AI-01 consumer reconciled an unrelated task ledger:
four scheduled, three attempted, two valid, one failed, one unattempted, and
scheduled completion rate 0.5. These are onboarding traces from local agent
consumers, not external users. They required no producer-internal imports.
No human integration time or empirical user effort was measured.

Onboarding exposed two contract limits. Protocol/dependency hashes lack file
locators, addressed by explicit bundle bindings. Result metrics need a supplied
experiment or a domain consumer's fixed definition; a standalone numeric value
does not identify its denominator. Split membership checks count and disjointness
but cannot interpret arbitrary domain payload rows. The consumers explicitly
check their own physics or ledger meaning.

The release preserves immutable schema bytes and demonstrates a proposed
W-to-kW migration with new payload bytes and digests. v0.2.0 metadata is explicitly
incompatible with the v0.1.0 validator; no general migration is invented.
Evidence classification fixtures cover synthetic, simulated and measured enums,
with explicit warnings that all example values remain synthetic. An accepted
classification cannot prove the underlying provenance is truthful.

This study supports the usefulness of semantic checks for these seeded errors.
It does not establish conformance on arbitrary scientific data, authorization,
unit algebra, physical feasibility, actual model-budget enforcement or
production readiness. H1's population-level improvement and H2's generalization
to real external users remain untested beyond these local cases. No other
portfolio project, model provider or physical system was evaluated.

Distribution is a locally tagged source package with pinned dependencies and
clean-export verification, documented in
[release evidence](../docs/results/2026/10-28/release.md). No remote repository,
GitHub PR, package-registry publication, hosted CI or fresh dependency
installation is claimed. GitHub CLI could not connect; its connected app has
no repository-creation operation. Storage Guard measured 14.0 GiB free against
34.0 GiB required for an ordinary install, so no dependencies were installed.
