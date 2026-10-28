# Public-contract consumer examples

Last updated: 2026-10-28

Two small consumers implement different domain checks using only the public
`research_contracts.validate` and `research_contracts.verify_payloads` interfaces.
They read no validator internals or producer-specific Python modules. Their data
formats were authored from the published artifact/result schemas and documented
contract semantics. Both use local files and synthetic data only.

From the repository root, with the package and its documented dependencies
available:

```sh
python examples/energy_consumer.py
python examples/evaluation_consumer.py
```

For source-tree development, prepend `PYTHONPATH=src` to each command.

- EN-03 reads a site-bus CSV, verifies its raw-byte digest and declared kW/h
  units, independently checks power balance, and integrates delivered energy.
  Expected result: four intervals and 4.0 kWh delivered. This demonstrates
  contract consumption, not a dispatch controller or completed EN-03 study.
- AI-01 reads an unrelated task-outcome JSON ledger and result record, checks
  their digests and association, and reconciles valid, failed, attempted,
  scheduled, and unattempted cases. Expected completion rate: 2/4 = 0.5, with
  one timeout and one scheduled case never attempted. This demonstrates
  denominator semantics, not provider/model performance.

The scripts are onboarding demonstrations within this release, not independent
external deployments. The authoring agent inspected public schemas and fixture
examples but did not inspect the validator implementation. No human review or
timed user-onboarding experiment is claimed. Executed outputs are recorded in
the release evidence once the frozen conformance protocol allows execution.

The draft artifact envelope has no rights grant; a passing validator never
authorizes use of arbitrary third-party data. The authored CSV/JSON examples
contain no personal information and are supplied solely for these repository
demonstrations. For external datasets the consumer must separately enforce
`dataset.rights.status`, allowed uses, and redistribution restrictions.

Observed interface limits: units and byte hashes are declared by the producer;
the generic validator cannot establish physical correctness, truthfulness,
sampling independence, or actual source history. Each consumer therefore checks
its own domain invariant. The draft result envelope has no standalone metric
definition reference, so the AI-01 consumer fixes and checks its metric locally;
full studies should bind the result to an experiment manifest through bundle
validation.
