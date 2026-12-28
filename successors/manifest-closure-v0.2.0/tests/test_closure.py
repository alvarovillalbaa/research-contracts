"""Exposed T2 interchange probes, separate from the original frozen corpus."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research_contracts import validate_bundle
from closure import (MAX_DEPTH, MAX_MANIFESTS, PROFILE, strict_json, validate_closed_bundle)
from fixtures import chain, dataset, experiment, read, reference, seed, write


class ClosureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="fnd01-closure-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        seed(self.root)

    def assert_issue(self, report, code):
        self.assertFalse(report["valid"])
        self.assertFalse(report["closure_complete"])
        self.assertIn(code, {error["code"] for error in report["errors"]})

    def test_unambiguous_reference_preserves_original_acceptance_and_inputs(self):
        bundle = experiment(self.root, [reference(self.root, "artifact.json")])
        before = deepcopy(bundle)
        self.assertEqual(validate_bundle(bundle, root=self.root), [])
        result = validate_closed_bundle(bundle, root=self.root)
        self.assertTrue(result["valid"])
        self.assertEqual(result["profile"], PROFILE)
        self.assertEqual(bundle, before)
        self.assertFalse(result["physical_validation"])
        self.assertFalse(result["data_rights_verified"])

    def test_duplicate_identity_and_nested_keys_reject_despite_correct_raw_digest(self):
        artifact = read(self.root, "artifact.json")
        for body in (json.dumps(artifact).replace("{", '{"artifact_id":"foreign-asset",', 1),
                     json.dumps(artifact).replace('"power_W": "W"', '"power_W":"kW","power_W":"W"')):
            (self.root / "ambiguous.json").write_text(body)
            bundle = experiment(self.root, [reference(self.root, "ambiguous.json")])
            self.assertEqual(validate_bundle(bundle, root=self.root), [])
            self.assert_issue(validate_closed_bundle(bundle, root=self.root), "closure.json")

    def test_transitive_payload_drift_is_not_hidden_by_a_valid_manifest_hash(self):
        artifact = read(self.root, "artifact.json")
        (self.root / "hidden.csv").write_bytes((self.root / "toy.csv").read_bytes())
        artifact["payload_path"] = "hidden.csv"
        leaf = write(self.root, "leaf.json", artifact)
        middle = dataset(self.root, "middle.json", leaf)
        bundle = experiment(self.root, [middle])
        self.assertTrue(validate_closed_bundle(bundle, root=self.root)["valid"])
        (self.root / "hidden.csv").write_text("corrupted T2 payload\n")
        self.assertEqual(validate_bundle(bundle, root=self.root), [])
        self.assert_issue(validate_closed_bundle(bundle, root=self.root), "payload.digest")

    def test_shared_diamond_dag_is_valid_and_counts_each_manifest_once(self):
        leaf = reference(self.root, "artifact.json")
        left = dataset(self.root, "left.json", leaf)
        right = dataset(self.root, "right.json", leaf)
        report = validate_closed_bundle(experiment(self.root, [left, right]), root=self.root)
        self.assertTrue(report["valid"])
        self.assertEqual(report["manifest_count"], 3)
        self.assertEqual(report["manifest_references"], 4)

    def test_declared_ancestry_cycle_rejects_without_needing_a_hash_fixed_point(self):
        placeholder = {"artifact_id": "manifest-a", "hash_scope": "manifest", "locator": "a.json", "sha256": "0" * 64}
        b = dataset(self.root, "b.json", placeholder)
        a = dataset(self.root, "a.json", b)
        self.assert_issue(validate_closed_bundle(experiment(self.root, [a]), root=self.root), "closure.cycle")

    def test_depth_budget_including_previously_cached_subtree(self):
        self.assertTrue(validate_closed_bundle(experiment(self.root, [chain(self.root, MAX_DEPTH)]), root=self.root)["valid"])
        self.assert_issue(validate_closed_bundle(experiment(self.root, [chain(self.root, MAX_DEPTH + 1, prefix="deep")]), root=self.root), "closure.depth")
        shared = chain(self.root, 3, prefix="shared")
        deep = shared
        for i in range(MAX_DEPTH - 2):
            deep = dataset(self.root, f"prefix-{i}.json", deep)
        self.assert_issue(validate_closed_bundle(experiment(self.root, [shared, deep]), root=self.root), "closure.depth")

    def test_unique_manifest_count_budget(self):
        refs = []
        for i in range(MAX_MANIFESTS + 1):
            artifact = read(self.root, "artifact.json"); artifact["artifact_id"] = f"artifact-{i}"
            refs.append(write(self.root, f"artifact-{i}.json", artifact))
        self.assert_issue(validate_closed_bundle(experiment(self.root, refs), root=self.root), "closure.count")

    def test_per_file_and_total_manifest_byte_budgets(self):
        artifact = read(self.root, "artifact.json"); artifact["limitations"] = ["X" * 2_000_001]
        huge = write(self.root, "huge.json", artifact)
        self.assert_issue(validate_closed_bundle(experiment(self.root, [huge]), root=self.root), "closure.bytes")
        refs = []
        for i in range(5):
            artifact = read(self.root, "artifact.json"); artifact["artifact_id"] = f"large-{i}";artifact["limitations"] = ["X" * 1_700_000]
            refs.append(write(self.root, f"large-{i}.json", artifact))
        self.assert_issue(validate_closed_bundle(experiment(self.root, refs), root=self.root), "closure.bytes")

    def test_untyped_unknown_version_and_nonfinite_manifests_reject(self):
        unknown = write(self.root, "unknown.json", {"metadata": "not a contract"})
        self.assert_issue(validate_closed_bundle(experiment(self.root, [unknown]), root=self.root), "closure.kind")
        artifact = read(self.root, "artifact.json"); artifact["schema_version"] = "9.0.0"
        incompatible = write(self.root, "incompatible.json", artifact)
        self.assert_issue(validate_closed_bundle(experiment(self.root, [incompatible]), root=self.root), "schema.const")
        (self.root / "nan.json").write_text('{"artifact_id":"x","value":NaN}')
        self.assert_issue(validate_closed_bundle(experiment(self.root, [reference(self.root, "nan.json")]), root=self.root), "closure.json")
        artifact = read(self.root, "artifact.json")
        body = json.dumps(artifact).replace("{", '{"overflow":1e999,', 1)
        (self.root / "overflow.json").write_text(body)
        self.assert_issue(validate_closed_bundle(experiment(self.root, [reference(self.root, "overflow.json")]), root=self.root), "number.nonfinite")

    def test_missing_digest_drift_remote_path_and_symlink_escape(self):
        good = reference(self.root, "artifact.json")
        for field, value in (("locator", "missing.json"), ("locator", "../outside.json"),
                             ("locator", "https://example.invalid/manifest.json"), ("sha256", "0" * 64)):
            ref = {**good, field: value}
            result = validate_closed_bundle(experiment(self.root, [ref]), root=self.root)
            self.assertFalse(result["valid"])
        (self.root / "escape.json").symlink_to(self.root.parent / "outside.json")
        result = validate_closed_bundle(experiment(self.root, [{**good, "locator": "escape.json"}]), root=self.root)
        self.assert_issue(result, "closure.path")

    def test_metadata_manifest_binding_and_protocol_file_bindings_still_apply(self):
        bundle = experiment(self.root, [reference(self.root, "artifact.json")])
        bundle["artifact"] = read(self.root, "artifact.json")
        bundle["artifact"]["limitations"] = ["different in-memory metadata"]
        self.assert_issue(validate_closed_bundle(bundle, root=self.root), "manifest.mismatch")
        bundle = experiment(self.root, [reference(self.root, "artifact.json")]);bundle.pop("bindings")
        self.assert_issue(validate_closed_bundle(bundle, root=self.root), "binding.missing")

    def test_no_network_or_caller_root_mutation(self):
        bundle = experiment(self.root, [reference(self.root, "artifact.json")])
        before = {p.name: (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
                  for p in self.root.iterdir() if p.is_file()}
        with patch("socket.socket", side_effect=AssertionError("network forbidden")), patch("socket.getaddrinfo", side_effect=AssertionError("DNS forbidden")):
            self.assertTrue(validate_closed_bundle(bundle, root=self.root)["valid"])
        after = {p.name: (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
                 for p in self.root.iterdir() if p.is_file()}
        self.assertEqual(before, after)

    def test_source_binding_or_invalid_root_never_receives_a_pass(self):
        bundle = experiment(self.root, [reference(self.root, "artifact.json")])
        self.assert_issue(validate_closed_bundle(bundle, root=self.root / "not-a-root"), "closure.input")
        with patch("closure.BINDING_SHA256", "0" * 64):
            self.assert_issue(validate_closed_bundle(bundle, root=self.root), "closure.input")
        with self.assertRaises(ValueError):
            strict_json(b'[]')


if __name__ == "__main__":
    unittest.main()
