"""AI-01 consumer: reconcile a synthetic task ledger with its result record."""

import json
from collections import Counter
from pathlib import Path

from research_contracts import validate, verify_payloads


def main():
    root = Path(__file__).resolve().parent / "data"
    artifact = json.loads((root / "evaluation-artifact.json").read_text())
    result = json.loads((root / "evaluation-result.json").read_text())
    errors = validate(artifact, "artifact")
    errors += validate(result, "result")
    errors += verify_payloads(artifact, root=root)
    errors += verify_payloads(result, root=root)
    if errors:
        raise SystemExit(json.dumps(errors, indent=2))
    if artifact["project_id"] != "AI-01" or result["project_id"] != "AI-01":
        raise SystemExit("Consumer expects AI-01 artifacts and results.")
    if result["metric_id"] != "scheduled-completion-rate" or result["estimate"]["unit"] != "dimensionless":
        raise SystemExit("Consumer expects a dimensionless scheduled-task completion rate.")
    if artifact["units"] != {"outcome": "dimensionless"}:
        raise SystemExit("Consumer expects categorical, dimensionless outcomes.")
    reference = result["analysis_artifact"]
    if (reference["artifact_id"], reference["sha256"], reference["locator"], reference["hash_scope"]) != (artifact["artifact_id"], artifact["payload_sha256"], artifact["payload_path"], "payload"):
        raise SystemExit("Result refers to another ledger.")
    tasks = json.loads((root / artifact["payload_path"]).read_text())
    if not tasks or len({task["task_id"] for task in tasks}) != len(tasks):
        raise SystemExit("Consumer requires a nonempty ledger with unique task IDs.")
    statuses = [task["status"] for task in tasks]
    if set(statuses) - {"valid", "failed", "unattempted"}:
        raise SystemExit("Unknown task outcome.")
    expected = {"scheduled_count": len(tasks), "unattempted_count": statuses.count("unattempted"), "attempted_count": statuses.count("valid") + statuses.count("failed"), "valid_count": statuses.count("valid"), "failed_count": statuses.count("failed")}
    if any(result[key] != value for key, value in expected.items()):
        raise SystemExit("Result counts disagree with the task ledger.")
    failures = Counter(task["reason"] for task in tasks if task["status"] == "failed")
    unattempted = Counter(task["reason"] for task in tasks if task["status"] == "unattempted")
    reported_failures = Counter()
    for item in result["failures"]:
        reported_failures[item["type"]] += item["count"]
    reported_unattempted = Counter()
    for item in result["unattempted_reasons"]:
        reported_unattempted[item["reason"]] += item["count"]
    if failures != reported_failures or unattempted != reported_unattempted:
        raise SystemExit("Result failure and unattempted reasons disagree with the ledger.")
    rate = expected["valid_count"] / expected["scheduled_count"]
    if result["estimate"]["value"] != rate:
        raise SystemExit("Scheduled-task completion rate disagrees with the ledger.")
    print(json.dumps({"consumer": "AI-01", "artifact_id": artifact["artifact_id"], **expected, "scheduled_completion_rate": rate, "evidence_class": result["evidence_class"]}, sort_keys=True))


if __name__ == "__main__":
    main()
