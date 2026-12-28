# Manifest closure profile 0.2.0

Last updated: 2026-11-16

This opt-in acceptance profile checks declared linked-manifest closure over the
unchanged FND-01 0.1.0 wire schemas. It addresses two exposed counterexamples:
duplicate identities in linked JSON were accepted with the last value winning,
and a valid manifest hash could hide drift in a deeper payload. The original
API, schema bytes, consumers and first conformance outcomes remain unchanged.

From the repository, use an existing compatible Python environment:

```sh
PYTHONPATH=src:successors/manifest-closure-v0.2.0 python -m unittest discover -s successors/manifest-closure-v0.2.0/tests -q
PYTHONPATH=src:successors/manifest-closure-v0.2.0 python successors/manifest-closure-v0.2.0/study.py --check
```

Call the versioned function explicitly; the old package API is not redirected:

```python
from pathlib import Path
from closure import validate_closed_bundle

report = validate_closed_bundle(documents, root=Path("my-explicit-root"))
accepted = report["valid"] and report["closure_complete"]
```

`documents` uses the original bundle shape. References remain relative to the
explicit caller root, including inside child manifests. Validation checks the
pinned owner implementation/schemas, rejects duplicate keys and nonfinite JSON,
verifies raw manifest hashes before interpretation, and verifies transitive
standard payload/configuration references. Shared DAG nodes are permitted;
active ancestry cycles fail. Existing direct linked-record and top-level
experiment binding checks still apply. It never fetches, installs, scans
unreferenced files, normalizes data or writes caller inputs.

Limits are 16 manifest edges from a supplied record, 128 unique manifest files,
2,000,000 bytes per manifest and 8,000,000 aggregate manifest bytes. These limits
do not bound reference fanout, caller-object size, total payload bytes or total
execution time. Payload hashes stream through the original validator, which
can re-read manifest files. The root must not be adversarially changed during
validation; this is not an atomic filesystem snapshot or an OS sandbox.

Closure means the declared standard manifest edges and file references only.
Digest-only provenance, lineage, protocol and dependency claims without file
locators cannot be resolved, including those in child experiments. A pass
establishes local interchange integrity, never authenticity, rights, physical
validity, scientific reproducibility or execution authority.

[Migration](../../docs/migrations/manifest-closure-0.2.0.md) explains the stronger
acceptance boundary. [Protocol](protocol.json), [case definitions](cases.json),
and [source freeze](freeze.json) bind the separate exposed T2 diagnostics. They
are authored convenience probes, not independent human review, new empirical
observations or a confirmatory holdout. `study.py --out NEW.json` refuses
overwrites and writes only the caller-selected new report after checks pass;
that evidence runner is separate from the read-only validation API. The
retained [first report](results/conformance.json) includes all 18 diagnostic
cases and exact rejection/code replay of all 41 original exposed cases.
The canonical [verification receipt](../../docs/results/2026/11-16/manifest-closure-0.2.0-verification.json)
records runtime versions, test evidence, original-source preservation and proof limits.
