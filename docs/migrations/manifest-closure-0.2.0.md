# Opt-in manifest closure migration

Last updated: 2026-11-16

`fnd01-manifest-closure/0.2.0` is a new acceptance profile, not a 0.2.0 wire
schema or package release. Keep every record's `schema_version: "0.1.0"`.
Existing consumers retain their old acceptance behavior until they explicitly
call the [versioned successor](../../successors/manifest-closure-v0.2.0/README.md).
No consumer is automatically migrated.

The old linked-manifest loader used ordinary JSON parsing and validated only
the immediate manifest metadata. A raw-byte hash therefore did not prevent
duplicate-key ambiguity, and a correctly hashed dataset-to-artifact chain
could hide drift in the artifact's payload. The new profile parses each
manifest unambiguously, checks its supported original schema, follows declared
manifest edges inside the same explicit root, and checks transitive standard
file references. It fails closed on unknown types/versions, unavailable or
escaping paths, conflicting hashes, cycles and manifest resource budgets.

Before adopting it, retain the old input and report, resolve duplicate fields
from the actual source rather than guessing, supply the required files under
one explicit root, and obtain a new profile report. Never relabel or overwrite
the old evidence. A rejection may expose previously accepted ambiguity or
missing bytes; it does not authorize repair, recovery overlays or execution.

Only declared standard references can be followed. Digest-only child
protocol/dependency identities and lineage/provenance claims without locators
remain unresolved. Manifest budgets do not cap payload bytes, reference count,
caller-object size or runtime, and filesystem atomicity is not established.
The report states these limits and keeps physical validation and rights
verification false.

The original schemas, source API, frozen corpus and first outcomes are
preserved. The new diagnostic protocol is retrospective and exploratory:
18 authored exposed T2 cases, zero new empirical observations and zero
independent confirmatory units. The original 41-case rejection/code replay is
an integrity check on retained outcomes, not a new study or a population
detection estimate. Further meaning/source changes after this profile's first
results require a new version with retained source and outcome bindings.
