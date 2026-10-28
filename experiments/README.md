# Frozen conformance study

This is a small synthetic interchange study for FND-01, separate from implementation-development tests. Its mutation cases were authored by a separate agent using the public draft schemas and specification, without inspecting or running the validator. The original ZIP examples are preserved byte for byte in `fixtures/`. This is separation within one agent team, not independent human review.

Before first execution, commit `protocol.json`, `cases.json`, `run_conformance.py`, and all fixture snapshots. Then create `freeze.json` with these fields:

```json
{
  "commit": "FULL_COMMIT_SHA",
  "frozen_at": "UTC_TIMESTAMP_ENDING_IN_Z",
  "files": {"experiments/protocol.json": "SHA256", "...": "..."}
}
```

Include every file under `experiments/` except `freeze.json` in `files`. The runner checks the committed and current bytes before importing the validator. A mismatch is a setup failure, not a study result.

Run from an environment containing the installed package:

```sh
python experiments/run_conformance.py
```

The runner writes `reports/conformance.json`, including every case, exception, issue list, denominator, and paired family count. It uses only the public package API. No provider, external dataset, human comparison, real actuator, or network call is part of the study.

The metadata variants labelled simulated and measured test whether the contract accepts those declarations; the underlying fixture bytes remain invented. Contract conformance cannot verify the truth of an evidence claim or grant data-use permission. Unresolved rights with an empty use list are valid quarantine metadata and authorize no execution.

The fixed convenience corpus does not support population confidence intervals or claims about independently sampled artifacts. Several mutations share one family. Any rerun after fixing the validator is analysis of an exposed corpus; retain the first report and describe that limitation rather than calling the rerun a new held-out study.
