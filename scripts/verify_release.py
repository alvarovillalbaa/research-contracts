"""Verify a committed source export without installs or checkout imports (T2)."""

import argparse
from hashlib import sha256
from importlib.metadata import version
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

ISOLATED_CHECK = r'''
import contextlib, hashlib, importlib.util, io, json, pathlib, runpy, shutil, sys, tempfile, unittest
from unittest.mock import patch
root = pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / "src"))
import research_contracts as api
assert pathlib.Path(api.__file__).is_relative_to(root)
assert not (root / ".git").exists()
outputs = {}
with patch("socket.socket", side_effect=AssertionError("Network forbidden during release verification")):
    suite = unittest.defaultTestLoader.discover(str(root / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
    assert result.wasSuccessful(), (result.errors, result.failures)
    outputs["unit_tests"] = result.testsRun
    for name in ("energy_consumer", "evaluation_consumer"):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            runpy.run_path(str(root / "examples" / (name + ".py")), run_name="__main__")
        outputs[name] = json.loads(output.getvalue())
    spec = importlib.util.spec_from_file_location("frozen_study", root / "experiments/run_conformance.py")
    study = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study)
    freeze = json.loads((root / "experiments/freeze.json").read_text())
    for relative, digest in freeze["files"].items():
        assert hashlib.sha256((root / relative).read_bytes()).hexdigest() == digest, relative
    cases = json.loads((root / "experiments/cases.json").read_text())["cases"]
    original = json.loads((root / "reports/conformance.json").read_text())
    recorded = {row["case_id"]: row for row in original["cases"]}
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="fnd01-export-case-") as directory:
            parent = pathlib.Path(directory)
            allowed = parent / "workspace"
            shutil.copytree(root / "experiments/fixtures", allowed)
            outside = parent / "outside.txt"
            outside.write_text("Synthetic file outside the case's allowed root.\n")
            (allowed / "outside-link").symlink_to(outside)
            document = study.make_case(case, outside)
            for pipeline, structure in (("structure_only", True), ("combined", False)):
                errors = study.run_pipeline(api, document, case["kind"], allowed, structure)
                expected = recorded[case["id"]][pipeline]
                assert bool(errors) == expected["rejected"]
                assert {e["code"] for e in errors} == {e["code"] for e in expected["issues"]}
    outputs["replayed_cases"] = len(cases)
    from research_contracts.cli import main
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert main(["validate", str(root / "fixtures/valid/artifact.json"), "--kind", "artifact", "--root", str(root / "fixtures/valid")]) == 0
    outputs["cli"] = json.loads(output.getvalue())
outputs["package_import"] = "export/src/research_contracts/__init__.py"
print(json.dumps(outputs))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/clean-export-replay.json")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Refusing to overwrite evidence; choose a new --output")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    archive = subprocess.check_output(["git", "archive", "--format=tar", revision], cwd=ROOT)
    with TemporaryDirectory(prefix="fnd01-release-export-") as directory:
        export = Path(directory)
        with tarfile.open(fileobj=io.BytesIO(archive)) as stream:
            stream.extractall(export, filter="data")
        completed = subprocess.run([sys.executable, "-I", "-c", ISOLATED_CHECK, str(export)],
                                   cwd=export, check=True, text=True, capture_output=True)
    report = {"status": "PASS", "source_revision": revision,
              "python_version": sys.version.split()[0], "python_executable_name": Path(sys.executable).name,
              "dependencies": {name: version(name) for name in
                  ("jsonschema", "referencing", "jsonschema-specifications", "attrs", "rpds-py")},
              "source_sha256": {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest()
                  for path in sorted((ROOT / "src").rglob("*"))
                  if path.is_file() and "__pycache__" not in path.parts},
              "mode": "gitless isolated source export; existing pinned dependency environment; no install",
              "checks": json.loads(completed.stdout)}
    target = args.output
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
