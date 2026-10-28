# Working in research-contracts

Last updated: 2026-10-28

This repository implements FND-01 only. EN-03 and AI-01 under examples/ are contract consumers, not implementations of those studies.

- Read README.md and docs/semantics/README.md before changing validation.
- Keep validation offline, read-only and confined to the caller's explicit root.
- Schemas under src/research_contracts/schemas/ are the immutable 0.1.0 contract; schemas/ is a navigation symlink. Change meaning only with a new version and migration record.
- Never treat an evidence classification or conformance pass as scientific validation or a grant of data rights.
- Use the standard-library unittest suite: `PYTHONPATH=src python -m unittest discover -s tests -p 'test_*.py'`.
- experiments/ is a separately authored frozen corpus. Changes after first analysis require a new protocol and must be reported as exploratory; preserve the original outcomes.
- Run `git diff --check`. Do not install dependencies or allocate large environments when Storage Guard fails.
