# research-contracts

Last updated: 2026-11-16

FND-01 v0.1.0: portable research evidence schemas and a read-only, offline
validator. Seven contracts cover artifacts, datasets, experiments, results,
decision requests/responses and trace events. The validator checks interchange
invariants and local file integrity; domain consumers still check physics,
scientific validity and permission to use data.

Requires Python 3.11+ and the dependencies pinned in [requirements.lock](requirements.lock).
In a suitable environment:

```sh
python -m pip install -r requirements.lock
python -m pip install --no-deps .
research-contracts validate fixtures/valid/artifact.json --kind artifact --root fixtures/valid
research-contracts verify-payloads fixtures/valid/experiment.json --root fixtures/valid
python examples/energy_consumer.py
python examples/evaluation_consumer.py
```

For development without installing, use `PYTHONPATH=src python -m research_contracts`
in place of `research-contracts`. No provider credentials, service or database is
needed. Install commands are instructions for an environment with sufficient
space; this release reused an existing environment without installing anything.

Each command emits JSON with `valid`, `mode`, `payloads_checked` and stable
`errors` containing a `code`, JSON Pointer `path` and `message`. Exit codes are
0 (pass), 1 (conformance rejection), 2 (invalid input). `--kind` is required;
unknown schema versions fail. `validate --structure-only` is an explicit
comparison mode and never checks payloads. Omit `--root` only when metadata
validation is sufficient. File references are relative to the caller's root,
never implicitly to the manifest's directory.

`validate --schemas schemas` accepts only the byte-identical v0.1.0 schema set.
The URN identifiers resolve from packaged files with network retrieval disabled.
Custom schemas and remote payloads are unsupported in this release.

The public Python interface returns a list of errors (empty means pass):

```python
from pathlib import Path
from research_contracts import validate, verify_payloads, validate_bundle

errors = validate(manifest, "artifact", root=Path("fixtures/valid"))
errors = verify_payloads(manifest, root=Path("fixtures/valid"))
errors = validate_bundle(documents, root=Path("fixtures/valid"))
```

`documents` is a mapping keyed by contract kind, with optional `trace-events`
for a complete ordered list and `bindings` for protocol/dependency file locators.
The CLI equivalent is `research-contracts validate-bundle bundle.json --root ROOT`.
See the [invariant catalog](docs/semantics/README.md) for what individual versus
linked validation establishes and how bindings work. Validation never writes
normalized records or silently migrates units.

An explicit [manifest closure profile 0.2.0](successors/manifest-closure-v0.2.0/README.md)
adds strict linked JSON parsing and bounded transitive standard-reference
checks while retaining the immutable 0.1.0 wire schemas and old API. Its
[migration record](docs/migrations/manifest-closure-0.2.0.md) defines the stronger
acceptance boundary; existing consumers are not automatically migrated.

Start with the [two consumer demonstrations](examples/README.md),
[migration policy](docs/migrations/README.md), [frozen conformance protocol](experiments/protocol.json)
and [method report](reports/method-report.md). Source specification snapshots
are in [docs/specs](docs/specs/FND-01-research-contracts.md); their proposed status
describes the original ZIP, not this implementation. [Provenance](SOURCES.md)
records their exact source and the execution boundary.

Verification:

```sh
PYTHONPATH=src python -m unittest discover -s tests -p 'test_*.py'
PYTHONPATH=src python experiments/run_conformance.py
git diff --check
```

The frozen corpus is separate from tests and implementation fixtures. Its
study runner requires the repository's Git history to verify the preregistered
commit. A gitless source distribution can run the CLI, tests and consumers;
`scripts/verify_release.py` verifies a clean export from a Git checkout and
replays the archived study outcomes without claiming a fresh holdout.
The study's
results describe a small synthetic conformance study and two local consumer
integrations. They do not establish general detection rates, physical validity,
external user onboarding time or production readiness. This repository
implements only FND-01; the other portfolio studies are separate work.

No redistribution license has been assigned to this initial personal release.
Do not infer an open-source license from the presence of schemas or examples.

[References](REFERENCES.md) · [Sources](SOURCES.md) · [Evidence limits](GAPS.md)
