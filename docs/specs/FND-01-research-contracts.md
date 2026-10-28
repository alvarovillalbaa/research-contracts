# FND-01 — Research contracts

**Proposed repository:** `research-contracts`  
**Status:** specification v0.1.0; implementation and experiments unexecuted.  
**Source relationship:** added enabling project for the [portfolio's repository-per-thesis intent](https://app.notion.com/p/402a1ee8bd068049accae3dcf68095ae), not a named thesis on the source page.

## 1. Problem and independent value

Twenty separately versioned projects need to exchange evidence without sharing one runtime or one team's undocumented assumptions. The failure to prevent is a syntactically valid artifact with the wrong units, split lineage, evidence class, producer version, or time meaning entering another study and producing a convincing but invalid result.

Deliver a small, offline-capable specification and validator package for artifacts, datasets, experiments, results, decision exchanges, and traces. Its independent user is a research engineer integrating heterogeneous studies. The useful product is a portable evidence contract and conformance suite; a hosted registry is an optional later product, not the minimum deliverable.

## 2. Questions and hypotheses

**RQ1:** Can one small envelope represent enough provenance to reproduce unrelated energy, aerospace, and AI study inputs without forcing their payloads into a universal domain model?

**RQ2:** Does an explicit semantic validation layer detect integration mistakes that structure-only validation misses, without unacceptable onboarding cost?

**H1, proposed:** On a frozen, independently authored set of seeded integration defects, schema plus domain-semantic validation detects more consequential defects than schema-only validation, while accepting all reviewed valid fixtures. Report paired detection differences and false-positive rates. A failure to improve is a valid result that should motivate a narrower contract.

**H2, proposed:** Two projects with different payload types can consume released artifacts using only the public contract, fixtures, and documentation, without importing producer internals. Measure integration work and unresolved ambiguities; do not generalize a two-project demonstration to all scientific software.

## 3. Scope and non-goals

In scope: versioned schemas; local validators; provenance and rights envelopes; unit and time declarations; immutable payload references; migration policies; conformance fixtures; a minimal command interface; and a short method report on interoperability failures.

Out of scope: a new general-purpose workflow engine, data lake, numerical solver, package manager, identity provider, full ontology, or mandatory hosted service. This project must not choose every domain's variables. It also cannot prove that a supplied dataset is truthful or that a physically plausible result is empirically valid.

## 4. Contract requirements

| ID | Requirement | Acceptance evidence |
|---|---|---|
| FND-01-R01 | Every artifact declares identity, producer, schema, payload digest, evidence class, and limitations | Valid fixtures cover synthetic, simulated, and measured evidence classes |
| FND-01-R02 | Dataset manifests expose rights, source/version, split/group/time policy, and lineage | Validator rejects absent rights state and inconsistent split references |
| FND-01-R03 | Experiments bind protocol, code, dependency, input, arm, metric, and budget versions | A run can be traced to an immutable manifest without resolving “latest” |
| FND-01-R04 | Results disclose denominators, failed attempts, metric semantics, and uncertainty | Rejected fixtures demonstrate count and metric-definition failures |
| FND-01-R05 | Decision and trace contracts preserve request identity, policy versions, bounded budgets, and stage order | Invalid action/status combinations and duplicate sequence violations detected |
| FND-01-R06 | Validation operates offline on allowlisted local schemas | No arbitrary remote schema fetch; path traversal and external-root references rejected |
| FND-01-R07 | Schema compatibility is independent of producer-language choice | At least two implementation adapters or an independent consumer exercise the same fixtures |
| FND-01-R08 | Breaking semantic changes require migration documentation | Old/new fixtures show conversion and preserved meaning or explicit incompatibility |

The draft schema dialect is [JSON Schema 2020-12](https://json-schema.org/draft/2020-12). Entity, activity, and responsibility concepts are informed by the [W3C PROV family overview](https://www.w3.org/TR/prov-overview/). This project proposes a compact JSON representation and makes no claim of full PROV conformance.

## 5. Inputs and outputs

Inputs are a local manifest plus referenced payloads and domain validator configuration. Outputs are a machine-readable validation report, human-readable errors with field paths, normalized metadata where lossless, and a reproducibility manifest. Validation is read-only; normalization or migration writes a new artifact version.

Suggested command surface, to implement later:

```text
research-contracts validate MANIFEST --schemas LOCAL_SCHEMA_DIR
research-contracts verify-payloads MANIFEST --root ALLOWED_ROOT
research-contracts compare OLD_MANIFEST NEW_MANIFEST
research-contracts migrate MANIFEST --to SCHEMA_VERSION --output NEW_PATH
```

The commands above are interface proposals, not commands already provided by this ZIP. Initial draft contracts and examples are in `contracts/`.

Use UTC timestamps with explicit source timezone where domain meaning requires it. Payload digests use SHA-256 over raw bytes. Unit metadata is mandatory for physical payloads and explicitly dimensionless when appropriate. Tolerances are domain fields; the generic validator must never invent them.

## 6. Conformance study

Build three sets: reviewed valid fixtures; seeded invalid fixtures; and real integration traces gathered during independent consumer onboarding. Seed errors across structural, identity, unit, chronology, provenance, permission, split lineage, and denominator categories. Keep the test corpus distinct from implementation-development fixtures.

Compare manual documentation-only checking, JSON structure checking, and structure plus semantic checking. Keep defect distribution and reviewer information fixed. Outcomes include consequential-defect detection, false rejection of valid inputs, actionable-error rate, validation latency by payload/manifest size, and integration time. A high detection rate achieved by rejecting everything is a failure.

The independent unit is an artifact family or independently authored defect family, not each mutated field. Group variants to avoid overstating sample size. If manual review is compared, randomize review order and blind expected outcomes; record reviewer experience and adjudication. A pilot determines a practical sample size and error taxonomy. Report intervals and per-category results rather than one inflated average.

## 7. Dependencies and cross-use

No internal portfolio runtime dependency is required. All repositories depend on a released contract version or vendor the needed schemas. AI-01 can score validation results, and AI-03 can provide a lineage challenge corpus, through optional artifact exchange. FND-01 must not import those consumers, which would invert the foundational dependency.

EN-03 contributes time/units/forecast-causality fixtures. AE-06 contributes frames, fidelity, and model-credibility metadata. AI-05 contributes permissions, temporal updates, and deletion lineage. These inputs improve the suite as separately versioned fixture releases. A bad consumer artifact must not cause a global schema change without review of other domains.

## 8. Repository layout and backlog

Use `schemas/`, `fixtures/valid/`, `fixtures/invalid/`, `src/validators/`, `src/cli/`, `docs/semantics/`, `docs/migrations/`, `experiments/`, and `reports/`.

| Task | Deliverable | Dependency |
|---|---|---|
| FND-01-T01 | Domain-neutral envelope definitions and explicit invariant catalog | Approved contract scope |
| FND-01-T02 | Valid and invalid fixtures for all seven contracts | T01 |
| FND-01-T03 | Offline validator with field-level error codes | T02 |
| FND-01-T04 | Payload digest/path and result-denominator semantic checks | T03 |
| FND-01-T05 | EN-03 and AI-01 independent consumer demonstrations | T03–T04, consumer fixtures |
| FND-01-T06 | Held-out seeded-defect study and onboarding analysis | Pilot and frozen protocol |
| FND-01-T07 | Release, migration policy, method report, documented limits | T05–T06 |

## 9. Completion gates

**G1:** Every contract has reviewed positive and negative fixtures. Each failure produces a stable, meaningful error. **G2:** Two unrelated consumers integrate without producer-internal imports. **G3:** An altered payload hash, ambiguous unit, invalid denominator, unauthorized path, and missing split lineage fail the appropriate validator. **G4:** All conformance results and false positives are reported under a frozen protocol. **G5:** A released package can validate the published examples from a clean environment with documented dependencies.

A measured detection improvement is a hypothesis, not a completion requirement. If the semantic layer creates more ambiguity than it removes, the report must state that and ship a smaller, defensible contract.

## 10. Risks and open choices

The main risk is over-generalization: making every project model its entire domain in one schema. Limit the common layer to provenance and interchange invariants. Another risk is false reassurance: conformance says a record is well-formed, not scientifically correct. Separate structure, domain semantics, empirical validation, and access authorization in all reports.

Choose package languages, distribution channels, license, and maintainers during implementation. A first validator can use one language, but portability is tested through a second consumer. The authoritative specification remains independent of that implementation.
