#!/usr/bin/env python3
"""Run the frozen synthetic study through the installed package's public API."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns


ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = ROOT / "experiments"
KINDS = (
    "artifact", "dataset", "experiment", "result", "decision-request",
    "decision-response", "trace-event",
)


def load(path):
    return json.loads(path.read_text())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def check_freeze():
    freeze = load(EXPERIMENTS / "freeze.json")
    commit = freeze["commit"]
    if len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit):
        raise ValueError("freeze.commit must be a full Git commit SHA")
    if not freeze["frozen_at"].endswith("Z"):
        raise ValueError("freeze.frozen_at must be UTC ending in Z")
    datetime.fromisoformat(freeze["frozen_at"].replace("Z", "+00:00"))
    expected_paths = {
        path.relative_to(ROOT).as_posix()
        for path in EXPERIMENTS.rglob("*")
        if path.is_file() and path.name != "freeze.json"
        and "__pycache__" not in path.parts
    }
    if set(freeze["files"]) != expected_paths:
        raise ValueError("freeze.files must cover exactly all study source files")
    for relative, expected in sorted(freeze["files"].items()):
        current = sha256((ROOT / relative).read_bytes()).hexdigest()
        committed = sha256(git("show", f"{commit}:{relative}")).hexdigest()
        if current != expected or committed != expected:
            raise ValueError(f"Frozen bytes differ: {relative}")
    return freeze


def replace(document, change, outside):
    parts = [p.replace("~1", "/").replace("~0", "~")
             for p in change["path"].split("/")[1:]]
    target = document
    for part in parts[:-1]:
        target = target[int(part)] if isinstance(target, list) else target[part]
    key = int(parts[-1]) if isinstance(target, list) else parts[-1]
    if change.get("remove"):
        del target[key]
    else:
        value = deepcopy(change["value"])
        target[key] = str(outside) if value == "$OUTSIDE" else value


def make_case(case, outside):
    records = {kind: load(EXPERIMENTS / "fixtures" / f"{kind}.json")
               for kind in KINDS}
    if case["kind"] == "bundle":
        document = {kind: obj for kind, obj in records.items()
                    if kind != "trace-event"}
        document["trace-events"] = [records["trace-event"]]
        for sequence, stage in [(1, "validation"), (2, "completion")]:
            event = deepcopy(records["trace-event"])
            event.update(event_id=f"heldout-event-{sequence}",
                         sequence=sequence, stage=stage)
            document["trace-events"].append(event)
        document["bindings"] = {
            "protocol": {"locator": "fixture-protocol.txt",
                         "sha256": records["experiment"]["protocol_sha256"]},
            "dependency_lock": {
                "locator": "fixture-environment.txt",
                "sha256": records["experiment"]["dependency_lock_sha256"],
            },
        }
    else:
        document = records[case["kind"]]
    for change in case["changes"]:
        replace(document, change, outside)
    operation = case.get("operation")
    if operation == "duplicate_arm":
        document["arms"].append(deepcopy(document["arms"][0]))
    elif operation == "duplicate_sequence":
        document["trace-events"][1]["sequence"] = 0
    elif operation == "after_completion":
        document["trace-events"][1]["stage"] = "completion"
        document["trace-events"][2]["stage"] = "tool_call"
    elif operation is not None:
        raise ValueError(f"Unregistered operation: {operation}")
    return document


def constituent_records(document, kind):
    if kind != "bundle":
        return [(kind, document)]
    records = [(name, obj) for name, obj in document.items()
               if name not in {"trace-events", "bindings"}]
    records.extend(("trace-event", obj) for obj in document["trace-events"])
    return records


def run_pipeline(api, document, kind, root, structure_only):
    records = constituent_records(document, kind)
    issues = []
    if structure_only:
        for name, obj in records:
            issues.extend(api.validate(obj, name, root=root, structure_only=True))
    else:
        if kind == "bundle":
            issues.extend(api.validate_bundle(document, root=root))
        else:
            issues.extend(api.validate(document, kind, root=root))
        for _, obj in records:
            issues.extend(api.verify_payloads(obj, root=root))
    if any(not isinstance(issue, dict) for issue in issues):
        raise TypeError("Public validation API returned a non-dictionary issue")
    return issues


def summarize(rows):
    invalid = [row for row in rows if not row["expected_valid"]]
    valid = [row for row in rows if row["expected_valid"]]
    result = {
        "scheduled": len(rows), "valid_scheduled": len(valid),
        "invalid_scheduled": len(invalid),
    }
    for name in ["structure_only", "combined"]:
        result[name] = {
            "invalid_detected": sum(row[name]["rejected"] for row in invalid),
            "invalid_missed": sum(not row[name]["rejected"] and
                                  row[name]["error"] is None for row in invalid),
            "valid_accepted": sum(not row[name]["rejected"] and
                                  row[name]["error"] is None for row in valid),
            "valid_false_rejections": sum(row[name]["rejected"] for row in valid),
            "execution_failures": sum(row[name]["error"] is not None for row in rows),
            "rejected_with_actionable_issues": sum(
                row[name]["rejected"] and row[name]["actionable"] for row in rows),
        }
    pairs = Counter()
    for row in invalid:
        if row["structure_only"]["error"] or row["combined"]["error"]:
            pairs["execution_failure"] += 1
            continue
        a, b = row["structure_only"]["rejected"], row["combined"]["rejected"]
        pairs["both" if a and b else "structure_only" if a
              else "combined_only" if b else "neither"] += 1
    result["paired_invalid"] = {key: pairs[key] for key in
        ["both", "structure_only", "combined_only", "neither", "execution_failure"]}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/conformance.json")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error("Refusing to overwrite study evidence; choose a new --output")
    freeze = check_freeze()
    protocol = load(EXPERIMENTS / "protocol.json")
    cases = load(EXPERIMENTS / "cases.json")["cases"]
    if len(cases) != protocol["case_count"] or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Registered case count or unique IDs do not reconcile")
    if sum(c["valid"] for c in cases) != protocol["positive_count"]:
        raise ValueError("Registered positive count does not reconcile")
    if sum(not c["valid"] for c in cases) != protocol["negative_count"]:
        raise ValueError("Registered negative count does not reconcile")

    # Import occurs only after validating the committed protocol and corpus.
    import research_contracts as api

    started = perf_counter_ns()
    rows = []
    for case in cases:
        if perf_counter_ns() - started > protocol["execution"]["max_wall_time_seconds"] * 10**9:
            raise TimeoutError("Study exceeded registered wall-time ceiling; no completed report")
        with TemporaryDirectory(prefix="research-contracts-conformance-") as directory:
            parent = Path(directory)
            workspace = parent / "workspace"
            shutil.copytree(EXPERIMENTS / "fixtures", workspace)
            outside = parent / "outside.txt"
            outside.write_text("Synthetic file outside the case's allowed root.\n")
            (workspace / "outside-link").symlink_to(outside)
            document = make_case(case, outside)
            row = {"case_id": case["id"], "family": case["family"],
                   "kind": case["kind"], "expected_valid": case["valid"],
                   "defect": case.get("defect")}
            for name, structure_only in [("structure_only", True), ("combined", False)]:
                before = perf_counter_ns()
                try:
                    issues = run_pipeline(api, deepcopy(document), case["kind"],
                                          workspace, structure_only)
                    error = None
                except Exception as exc:
                    issues = []
                    error = f"{type(exc).__name__}: {exc}"
                actionable = bool(issues) and all(
                    isinstance(i.get("code"), str) and bool(i["code"])
                    and isinstance(i.get("path"), str)
                    and isinstance(i.get("message"), str) and bool(i["message"])
                    for i in issues
                )
                row[name] = {"rejected": bool(issues), "issues": issues,
                             "error": error, "actionable": actionable,
                             "elapsed_ns": perf_counter_ns() - before}
            rows.append(row)
    groups = defaultdict(list)
    for row in rows:
        groups[row["family"]].append(row)
    overall = summarize(rows)
    combined = overall["combined"]
    passed = (combined["invalid_detected"] == len([c for c in cases if not c["valid"]])
              and combined["valid_accepted"] == protocol["positive_count"]
              and combined["execution_failures"] == 0)
    report = {
        "protocol_id": protocol["protocol_id"], "freeze": freeze,
        "executed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "implementation_revision": git("rev-parse", "HEAD").decode().strip(),
        "implementation_worktree_status": git("status", "--short").decode().splitlines(),
        "python_version": sys.version.split()[0],
        "study_status": "completed", "registered_invariants_pass": passed,
        "prior_default_report_exists": (ROOT / "reports/conformance.json").exists(),
        "scope": protocol["scope"], "uncertainty": protocol["analysis"]["uncertainty"],
        "manual_review": protocol["manual_review"],
        "overall": overall,
        "families": {name: summarize(group) for name, group in sorted(groups.items())},
        "cases": rows,
        "elapsed_ns": perf_counter_ns() - started,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"study_status": report["study_status"],
                      "registered_invariants_pass": passed, "overall": overall}, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
