"""T2: synthetic, local-only contract and integrity checks; no service calls."""

from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from research_contracts import validate, validate_bundle, verify_payloads
from research_contracts.cli import main


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures/valid"
KINDS = ("artifact", "dataset", "experiment", "result", "decision-request", "decision-response", "trace-event")


def fixture(kind):
    return json.loads((FIXTURES / (kind + ".json")).read_text())


class Contracts(unittest.TestCase):
    def test_published_contracts_and_corrupt_examples(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                self.assertEqual(validate(fixture(kind), kind, root=FIXTURES), [])
                invalid = json.loads((ROOT / "fixtures/invalid" / (kind + ".json")).read_text())
                errors = validate(invalid, kind)
                self.assertTrue(errors)
                self.assertTrue(all(set(error) == {"code", "path", "message"} for error in errors))
                self.assertEqual(errors, validate(invalid, kind))

    def test_arithmetic_is_beyond_structure(self):
        document = fixture("result")
        document["attempted_count"] += 1
        self.assertEqual(validate(document, "result", structure_only=True), [])
        self.assertIn("result.count", {e["code"] for e in validate(document, "result")})

    def test_split_overlap_and_whitespace_unit(self):
        document = fixture("dataset")
        document["splits"].append({"name": "leaked", "record_ids": [document["splits"][0]["record_ids"][0]]})
        self.assertIn("split.overlap", {e["code"] for e in validate(document, "dataset")})
        artifact = fixture("artifact")
        artifact["units"] = {"power_W": " "}
        self.assertIn("unit.ambiguous", {e["code"] for e in validate(artifact, "artifact")})

    def test_payload_change_and_unauthorized_paths(self):
        document = fixture("artifact")
        document["payload_sha256"] = "0" * 64
        self.assertIn("payload.digest", {e["code"] for e in verify_payloads(document, root=FIXTURES)})
        for path in ("../outside", "/etc/passwd", "https://example.invalid/data", "%2e%2e/outside", "file:toy.csv", "toy.csv#fragment"):
            document["payload_path"] = path
            with self.subTest(path=path):
                self.assertIn("path.unauthorized", {e["code"] for e in verify_payloads(document, root=FIXTURES)})
        with tempfile.TemporaryDirectory(prefix="fnd01-path-") as directory:
            allowed = Path(directory) / "allowed"
            allowed.mkdir()
            outside = Path(directory) / "outside"
            outside.write_text("protected")
            (allowed / "link").symlink_to(outside)
            document["payload_path"] = "link"
            self.assertIn("path.unauthorized", {e["code"] for e in verify_payloads(document, root=allowed)})

    def test_schemas_never_fetch_network_and_cannot_be_replaced(self):
        with patch("socket.socket", side_effect=AssertionError("No network allowed")):
            self.assertEqual(validate(fixture("artifact"), "artifact", schemas=ROOT / "schemas"), [])
            with tempfile.TemporaryDirectory(prefix="fnd01-schemas-") as directory:
                for source in (ROOT / "schemas").glob("*.json"):
                    shutil.copyfile(source, Path(directory) / source.name)
                target = Path(directory) / "artifact.schema.json"
                obj = json.loads(target.read_text())
                obj["$ref"] = "https://example.invalid/schema.json"
                target.write_text(json.dumps(obj))
                self.assertEqual(validate(fixture("artifact"), "artifact", schemas=Path(directory))[0]["code"], "schema.untrusted")

    def test_unknown_versions_and_mutable_aliases(self):
        document = fixture("artifact")
        document["schema_version"] = "9.0.0"
        self.assertTrue(validate(document, "artifact"))
        document["schema_version"] = "0.1.0"
        document["producer_version"] = "latest"
        self.assertIn("version.mutable", {e["code"] for e in validate(document, "artifact")})

    def test_evidence_classes_are_not_truth_claims(self):
        for classification in ("simulated", "measured"):
            document = fixture("artifact-" + classification)
            self.assertEqual(validate(document, "artifact", root=FIXTURES), [])
            self.assertIn("synthetic", document["limitations"][0])

    def test_migration_is_explicitly_incompatible_and_preserves_energy_scale(self):
        root = ROOT / "fixtures/migrations"
        old = json.loads((root / "power-W.json").read_text())
        new = json.loads((root / "power-kW.json").read_text())
        self.assertEqual(validate(old, "artifact", root=root), [])
        self.assertIn("schema.const", {e["code"] for e in validate(new, "artifact", root=root)})
        self.assertEqual(verify_payloads(new, root=root), [])
        watts = json.loads((root / old["payload_path"]).read_text())["power"]
        kilowatts = json.loads((root / new["payload_path"]).read_text())["power"]
        self.assertEqual(watts, [value * 1000 for value in kilowatts])

    def test_metric_and_budget_associations(self):
        bundle = {kind: fixture(kind) for kind in KINDS}
        self.assertEqual(validate_bundle(bundle), [])
        bundle["result"]["metric_id"] = "undefined"
        bundle["decision-response"]["request_id"] = "other"
        bundle["decision-response"]["usage"]["tool_calls"] = 1
        errors = {e["code"] for e in validate_bundle(bundle)}
        self.assertTrue({"metric.undefined", "identity.decision", "budget.exceeded"}.issubset(errors))

    def test_trace_sequence_and_stage_order(self):
        first = fixture("trace-event")
        events = []
        for index, stage in enumerate(("observation_received", "validation", "completion")):
            event = deepcopy(first)
            event.update(event_id=f"event-{index}", sequence=index, stage=stage)
            events.append(event)
        self.assertEqual(validate_bundle({"trace-events": events}), [])
        events[1]["sequence"] = 0
        self.assertIn("trace.sequence", {e["code"] for e in validate_bundle({"trace-events": events})})
        events[0]["stage"] = "completion"
        self.assertIn("trace.stage_order", {e["code"] for e in validate_bundle({"trace-events": events})})

    def test_nonfinite_numbers_and_cli_input_errors(self):
        document = fixture("result")
        document["estimate"]["value"] = float("nan")
        self.assertIn("number.nonfinite", {e["code"] for e in validate(document, "result")})
        with tempfile.TemporaryDirectory(prefix="fnd01-json-") as directory:
            path = Path(directory) / "bad.json"
            for body in ('{"a":1,"a":2}', '{"value":NaN}', '[]'):
                path.write_text(body)
                out = StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(["validate", str(path), "--kind", "artifact"]), 2)
                self.assertEqual(json.loads(out.getvalue())["errors"][0]["code"], "INPUT")

    def test_cli_is_read_only_and_payload_reporting_is_explicit(self):
        path = FIXTURES / "artifact.json"
        before = sha256(path.read_bytes()).hexdigest()
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["validate", str(path), "--kind", "artifact", "--root", str(FIXTURES)]), 0)
        self.assertTrue(json.loads(out.getvalue())["payloads_checked"])
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), before)
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["validate", str(path), "--kind", "artifact", "--structure-only", "--root", str(FIXTURES)]), 0)
        self.assertFalse(json.loads(out.getvalue())["payloads_checked"])


if __name__ == "__main__":
    unittest.main()
