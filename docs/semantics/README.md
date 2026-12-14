# Interchange invariants, v0.1.0

Last updated: 2026-11-16

`validate` first checks the Draft 2020-12 schema and supported version, then
semantic rules, then (if a root was supplied) file integrity. Semantics run only
on structurally valid records. `verify_payloads` checks standard reference
locators and SHA-256 over raw bytes; it is not structural validation.
`validate_bundle` checks supplied records and their relationships. Omitted
records cannot be cross-checked; a metadata-only pass is not a complete
reproducibility or execution authorization claim.

These are the retained 0.1.0 API semantics. The opt-in
[manifest closure profile](../../successors/manifest-closure-v0.2.0/README.md)
requires strict linked JSON and transitive standard-reference checks. Its
scope and manifest resource limits are explicit; it does not change this API
or resolve digest-only claims without locators.

| Requirement | Invariant | Representative code |
|---|---|---|
| R01 | Identity, producer, digest, evidence class, limitations and explicit units | `schema.required`, `unit.ambiguous` |
| R02 | Rights state and split policy present; split names/IDs disjoint; membership reconciles with row count; no self-parent | `split.overlap`, `split.count`, `lineage.self_parent` |
| R03 | Protocol, dependency and input hashes; named arms/metrics; no mutable version aliases | `version.mutable`, `metric.undefined`, `arm.duplicate` |
| R04 | Attempted = valid + failed; scheduled = attempted + unattempted; reason counts reconcile; independent units <= attempts; intervals ordered | `result.count`, `result.interval` |
| R05 | Request/response identity and validator version preserved; registered arm budgets cannot increase; actual usage stays in bounds | `identity.decision`, `budget.escalation`, `budget.exceeded` |
| R05 | Event IDs distinct; sequences strictly increase per run; one initial observation and final completion per request; successful completion needs validation | `trace.sequence`, `trace.stage_order`, `trace.incomplete` |
| R06 | Only packaged schema URNs, relative local paths inside root, raw-byte SHA-256 | `schema.untrusted`, `path.unauthorized`, `payload.digest` |
| R07 | Consumers use public records and API, independently check domain meaning | See examples/ |
| R08 | Unsupported semantic versions rejected rather than silently converted | `schema.const`; see migrations/ |

Record timestamps explicitly use UTC. A decision deadline follows observation
time. Budgets include model/tool calls, tokens, wall time and spend/currency;
checking a declared usage value cannot prove an executor obeyed it. Monotonic
trace sequence defines ordering; timestamps alone cannot establish it across
machines. Repeated model/tool stages are allowed for bounded iterative calls.

Units such as `W`, `kW`, `h`, `kWh` and `dimensionless` are explicit strings.
Whitespace and placeholders (`unknown`, `?`, `unitless`, etc.) fail. This is not
a unit algebra system: a plausible but incorrect unit requires the consumer's
domain validation. The result's metric ID and unit must match the supplied
experiment; definitions, denominator and aggregation are nonblank. Natural
language metric definitions cannot be proven mathematically by this validator.

An unresolved rights manifest with empty `allowed_uses` is valid quarantine
metadata and grants no use. Unresolved rights with claimed permitted uses fail.
No schema pass grants access, verifies consent or performs authorization.
Split membership counts and overlap are checked; actual deduplication,
group/time isolation and factual ancestry remain consumer responsibilities.

`verify_payloads` covers artifact payloads, standard artifact references,
input manifests and arm configurations. The original experiment contract gives
protocol and dependency digests without locators. Supply explicit bindings:

```json
{
  "experiment": {},
  "bindings": {
    "protocol": {"locator": "protocol.txt", "sha256": "<64 hex characters>"},
    "dependency_lock": {"locator": "requirements.lock", "sha256": "<64 hex characters>"}
  }
}
```

Replace the empty experiment and placeholder hashes with actual records. A
binding must match the experiment digest and, with a root, the actual file.
Both bindings are required when validating an experiment in a bundle with a
root. Referenced standard manifests are also validated and compared to supplied
in-memory records, preventing a caller from changing semantic metadata while
retaining an old file hash (`manifest.mismatch`).
Without these bindings digest-only fields assert identity but do not locate
the bytes. Validation is read-only; all lossless metadata is returned unchanged
in the caller's original object. To reproduce an exchange, retain the manifests,
all referenced bytes, binding records, schema version and validation report.

Filesystem confinement assumes the local root is not concurrently mutated by
an adversary. It rejects absolute paths, traversal (including encoded traversal),
URI schemes and symlinks escaping the root. It is not an OS sandbox, a data
authenticity mechanism or a guarantee against concurrent filesystem races.
