"""Read-only validation diagnostics; only an explicit new --out writes a report."""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import research_contracts as original
from closure import HERE, PROFILE, digest, validate_closed_bundle
from fixtures import OWNER, chain, dataset, experiment, read, reference, seed, write


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_freeze():
    freeze = json.loads((HERE / "freeze.json").read_text())
    expected = {p.relative_to(HERE).as_posix() for p in HERE.rglob("*")
                if p.is_file() and p.suffix in {".py", ".json"} and p.name != "freeze.json"
                and "results" not in p.relative_to(HERE).parts}
    if expected != set(freeze["files"]):
        raise ValueError("Successor source discovery differs from the explicit freeze")
    for name, expected_hash in freeze["files"].items():
        if sha(HERE / name) != expected_hash:
            raise ValueError("Frozen successor bytes differ: " + name)
    for name, expected_hash in freeze["owner_inputs"].items():
        if sha(OWNER / name) != expected_hash:
            raise ValueError("Frozen owner input differs: " + name)
    return freeze


def make_probe(case_id, root):
    artifact = read(root, "artifact.json")
    if case_id == "simple":
        refs = [reference(root, "artifact.json")]
    elif case_id == "diamond":
        leaf = reference(root, "artifact.json")
        refs = [dataset(root, "left.json", leaf), dataset(root, "right.json", leaf)]
    elif case_id in {"duplicate-identity", "duplicate-unit", "nonfinite-constant", "exponent-overflow"}:
        body = json.dumps(artifact)
        if case_id == "duplicate-identity":
            body = body.replace("{", '{"artifact_id":"foreign-asset",', 1)
        elif case_id == "duplicate-unit":
            body = body.replace('"power_W": "W"', '"power_W":"kW","power_W":"W"')
        else:
            value = "NaN" if case_id == "nonfinite-constant" else "1e999"
            body = body.replace("{", '{"overflow":' + value + ',', 1)
        (root / "probe.json").write_text(body)
        refs = [reference(root, "probe.json")]
    elif case_id == "transitive-payload-drift":
        (root / "hidden.csv").write_bytes((root / "toy.csv").read_bytes())
        artifact["payload_path"] = "hidden.csv"
        refs = [dataset(root, "middle.json", write(root, "leaf.json", artifact))]
        (root / "hidden.csv").write_text("corrupted T2 payload\n")
    elif case_id == "untyped":
        refs = [write(root, "untyped.json", {"metadata": "not a contract"})]
    elif case_id == "unsupported-version":
        artifact["schema_version"] = "9.0.0"
        refs = [write(root, "incompatible.json", artifact)]
    elif case_id in {"digest-drift", "missing-file", "symlink-escape", "traversal"}:
        ref = reference(root, "artifact.json")
        if case_id == "digest-drift":
            ref["sha256"] = "0" * 64
        else:
            if case_id == "symlink-escape":
                (root.parent / "outside.json").write_bytes((root / "artifact.json").read_bytes())
                (root / "escape.json").symlink_to(root.parent / "outside.json")
            ref["locator"] = {"missing-file": "missing.json", "symlink-escape": "escape.json", "traversal": "../outside.json"}[case_id]
        refs = [ref]
    elif case_id == "cycle":
        placeholder = {"artifact_id": "manifest-a", "hash_scope": "manifest", "locator": "a.json", "sha256": "0" * 64}
        refs = [dataset(root, "a.json", dataset(root, "b.json", placeholder))]
    elif case_id == "depth":
        refs = [chain(root, 17)]
    elif case_id == "count":
        refs = []
        for index in range(129):
            item = deepcopy(artifact); item["artifact_id"] = f"count-{index}"
            refs.append(write(root, f"count-{index}.json", item))
    elif case_id in {"single-file-bytes", "aggregate-bytes"}:
        refs = []
        for index in range(1 if case_id == "single-file-bytes" else 5):
            item = deepcopy(artifact); item["artifact_id"] = f"bytes-{index}"
            item["limitations"] = ["X" * (2_000_001 if case_id == "single-file-bytes" else 1_700_000)]
            refs.append(write(root, f"bytes-{index}.json", item))
    else:
        raise ValueError("Unregistered probe")
    return experiment(root, refs)


def original_replay():
    spec = importlib.util.spec_from_file_location("original_conformance", OWNER / "experiments/run_conformance.py")
    runner = importlib.util.module_from_spec(spec); spec.loader.exec_module(runner)
    freeze = runner.check_freeze()
    prior = json.loads((OWNER / "reports/conformance.json").read_text())
    retained = {row["case_id"]: row for row in prior["cases"]}
    cases = json.loads((OWNER / "experiments/cases.json").read_text())["cases"]
    rows = []
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="fnd01-original-replay-") as directory:
            parent = Path(directory); root = parent / "root"
            shutil.copytree(OWNER / "experiments/fixtures", root)
            outside = parent / "outside.txt"; outside.write_text("Synthetic file outside the case's allowed root.\n")
            (root / "outside-link").symlink_to(outside)
            document = runner.make_case(case, outside)
            row = {"case_id": case["id"], "modes": {}}
            for name, structure in (("structure_only", True), ("combined", False)):
                issues = runner.run_pipeline(original, deepcopy(document), case["kind"], root, structure)
                before = retained[case["id"]][name]
                codes = sorted({e["code"] for e in issues})
                same = (before["error"] is None and bool(issues) == before["rejected"]
                        and codes == sorted({e["code"] for e in before["issues"]}))
                if not same:
                    raise ValueError("Original corpus replay changed: " + case["id"] + "/" + name)
                row["modes"][name] = {"rejected": bool(issues), "codes": codes, "matches_retained": same}
            rows.append(row)
    return {"cases": rows, "case_count": len(rows), "all_match": True, "source_freeze": freeze,
            "retained_report_sha256": sha(OWNER / "reports/conformance.json"),
            "claim_limit": "Exact exposed-corpus rejection/code replay; no new holdout or original report rewrite"}


def run():
    freeze = check_freeze()
    definitions = json.loads((HERE / "cases.json").read_text())
    rows = []
    with patch("socket.socket", side_effect=AssertionError("network forbidden")), patch("socket.getaddrinfo", side_effect=AssertionError("DNS forbidden")):
        for case in definitions["cases"]:
            with tempfile.TemporaryDirectory(prefix="fnd01-profile-probe-") as directory:
                root = Path(directory) / "root"; root.mkdir(); seed(root)
                bundle = make_probe(case["id"], root)
                inputs = {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob("*")) if p.is_file() and not p.is_symlink()}
                before = [(p.name, p.lstat().st_mtime_ns) for p in sorted(root.iterdir())]
                legacy = original.validate_bundle(deepcopy(bundle), root=root)
                result = validate_closed_bundle(bundle, root=root)
                if before != [(p.name, p.lstat().st_mtime_ns) for p in sorted(root.iterdir())]:
                    raise ValueError("Validator mutated caller root")
                expected = case.get("expected_valid", False)
                if result["valid"] != expected or (not expected and case["expected_code"] not in {e["code"] for e in result["errors"]}):
                    raise ValueError("Diagnostic mismatch: " + case["id"])
                rows.append({"case_id": case["id"], "expected_valid": expected, "inputs": inputs,
                             "legacy_valid": not legacy, "legacy_codes": sorted({e["code"] for e in legacy}),
                             "profile_report": result})
        replay = original_replay()
    return {"profile": PROFILE, "source_freeze": freeze, "classification": definitions["classification"],
            "cases": rows, "case_count": len(rows), "all_expected": True, "original_corpus_replay": replay,
            "new_empirical_observations": 0, "new_independent_confirmatory_units": 0,
            "network_and_dns_denied": True, "caller_root_writes": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.check == (args.out is not None):
        parser.error("Choose exactly --check or an explicit new --out")
    if args.check:
        print(json.dumps({"profile": PROFILE, "source_freeze": check_freeze(), "checked": True}, sort_keys=True))
        return
    if args.out.exists():
        parser.error("Refusing to overwrite evidence")
    report = run()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False); stream.write("\n")
    print(json.dumps({"cases": report["case_count"], "all_expected": True, "original_replay": report["original_corpus_replay"]["case_count"]}))


if __name__ == "__main__":
    main()
