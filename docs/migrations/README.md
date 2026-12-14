# Semantic version and migration policy

Last updated: 2026-11-16

The shipped contracts support only `0.1.0`. Preserve those schema bytes. Changes
to required fields, evidence meaning, denominators, units or reference semantics
require a new version even if every JSON type remains unchanged. Documentation
clarifications that preserve accepted records and meaning can remain compatible.

The [manifest closure profile 0.2.0](manifest-closure-0.2.0.md) is an explicit
stronger acceptance boundary over unchanged 0.1.0 wire records. It is isolated
from the package API and the illustrative W-to-kW wire migration below.

The [old fixture](../../fixtures/migrations/power-W.json) is a valid v0.1.0
artifact. The [new fixture](../../fixtures/migrations/power-kW.json) illustrates a
proposed incompatible v0.2.0 conversion: raw values change from W to kW, the
payload bytes and digest change, and the version changes. It is deliberately
rejected by this v0.1.0 validator. It is not a released v0.2.0 schema.

Never relabel a W payload as kW or replace its digest without converting the
bytes. A future converter must write new output, retain the old input, preserve
lineage and evidence classification, and verify domain equivalence explicitly.
The migration fixture test checks numerical equivalence for this demonstration.
No generic `migrate` or `compare` command is provided: these were proposed CLI
surfaces in the source spec, and the current release reports explicit
incompatibility rather than inventing conversion semantics for arbitrary data.
