"""Opt-in strict manifest closure over immutable FND-01 0.1.0 wire records."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from research_contracts import validator as original

PROFILE = "fnd01-manifest-closure/0.2.0"
HERE = Path(__file__).resolve().parent
BINDING_SHA256 = "4406c4b4686481b3192602966e487e0edb6f8fbc971d5ae7765c2f070362eabf"
PROTOCOL_SHA256 = "03ff320c74fc81ecaf714fa9d60c34059ac80c80420df71d4ab07e2e95b450cd"
MAX_DEPTH, MAX_MANIFESTS = 16, 128
MAX_MANIFEST_BYTES, MAX_TOTAL_MANIFEST_BYTES = 2_000_000, 8_000_000


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result

    def reject(value):
        raise ValueError("nonfinite JSON constant: " + value)

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject)
    if not isinstance(value, dict):
        raise ValueError("manifest must be a JSON object")
    return value


def source_binding():
    raw = (HERE / "baseline-binding.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != BINDING_SHA256:
        raise ValueError("baseline binding changed")
    if hashlib.sha256((HERE / "protocol.json").read_bytes()).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("profile protocol changed")
    binding = json.loads(raw)
    for name, expected in binding["files"].items():
        if hashlib.sha256((Path(original.__file__).parent / name).read_bytes()).hexdigest() != expected:
            raise ValueError("unsupported 0.1.0 source/schema: " + name)
    return {"wire_version": "0.1.0", "files": binding["files"],
            "baseline_binding_sha256": BINDING_SHA256, "protocol_sha256": PROTOCOL_SHA256,
            "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def validate_closed_bundle(documents, *, root):
    """Return a bounded closure report; never normalize records, fetch or write inputs."""
    errors, visited, heights, active = [], {}, {}, set()
    total_bytes = references = 0
    report = {"profile": PROFILE, "valid": False, "closure_complete": False,
              "manifest_count": 0, "manifest_bytes": 0, "manifest_references": 0,
              "input_sha256": None, "source_binding": None,
              "limits": {"maximum_manifest_depth": MAX_DEPTH, "maximum_unique_manifests": MAX_MANIFESTS,
                         "maximum_manifest_bytes": MAX_MANIFEST_BYTES, "maximum_total_manifest_bytes": MAX_TOTAL_MANIFEST_BYTES},
              "physical_validation": False, "data_rights_verified": False,
              "closure_scope": "Declared standard manifest edges and their standard file references only",
              "limitations": ["Manifest budgets do not bound total payload bytes, reference count or caller-object size; original payload hashing streams files.",
                              "Digest-only provenance, lineage, protocol and dependency claims without locators cannot be resolved, including in child experiments.",
                              "No filesystem atomicity guarantee; the explicit caller root must not be adversarially mutated during validation."],
              "claim_limit": "Local interchange integrity only; no authenticity, scientific validity or execution/data-use authority"}

    def fail(code, path, message):
        errors.append({"code": code, "path": path, "message": message})

    def adapt(found, prefix):
        for error in found:
            errors.append({**error, "path": prefix + error["path"],
                           "message": error["message"].replace(str(allowed), "<root>")})

    def manifest(ref, path, depth):
        nonlocal total_bytes, references
        references += 1
        try:
            # The helper is source-pinned above and retains the original exact
            # URI/traversal/symlink-root policy; it does not read or write bytes.
            target = original._local_path(ref.get("locator"), allowed)
        except (ValueError, OSError, RuntimeError):
            fail("closure.path", path, "Manifest is missing or outside the caller root")
            return
        if target in active:
            fail("closure.cycle", path, "Manifest references form an active ancestry cycle")
            return
        if depth > MAX_DEPTH:
            fail("closure.depth", path, "Manifest graph exceeds the depth budget")
            return
        if target in visited:
            if visited[target] != ref.get("sha256"):
                fail("closure.reference_conflict", path, "The same manifest path has inconsistent digests")
            if depth + heights[target] > MAX_DEPTH:
                fail("closure.depth", path, "A shared manifest subtree exceeds the depth budget here")
            return heights[target]
        if len(visited) >= MAX_MANIFESTS:
            fail("closure.count", path, "Manifest graph exceeds the unique-file budget")
            return
        size = target.stat().st_size
        if size > MAX_MANIFEST_BYTES or total_bytes + size > MAX_TOTAL_MANIFEST_BYTES:
            fail("closure.bytes", path, "Manifest bytes exceed the per-file or total budget")
            return
        raw = target.read_bytes()
        if len(raw) != size:
            fail("closure.changed", path, "Manifest changed during validation")
            return
        actual = hashlib.sha256(raw).hexdigest()
        if actual != ref.get("sha256"):
            fail("closure.digest", path, "Manifest SHA-256 differs from its referenced bytes")
            return
        visited[target] = actual
        heights[target] = 0
        total_bytes += len(raw)
        try:
            child = strict_json(raw)
        except (ValueError, UnicodeError, RecursionError):
            fail("closure.json", path, "Referenced manifest must be unambiguous finite JSON object data")
            return
        kind = original._document_kind(child)
        if kind is None:
            fail("closure.kind", path, "Referenced manifest must identify a known FND-01 contract")
            return
        found = original.validate(child, kind)
        adapt(found, path)
        if found:
            return
        active.add(target)
        try:
            heights[target] = node(child, path, depth)
        finally:
            active.remove(target)
        return heights[target]

    def node(document, prefix, depth):
        before = len(errors)
        height = 0
        for location, ref in original._walk(document):
            if isinstance(ref, dict) and ref.get("hash_scope") == "manifest" and "locator" in ref:
                height = max(height, 1 + (manifest(ref, prefix + original._ptr(location), depth + 1) or 0))
        # Check payload/configuration hashes only after all manifests in this
        # node passed resource guards; avoid reading an oversized manifest again.
        if len(errors) == before:
            adapt(original.verify_payloads(document, root=allowed), prefix)
        return height

    try:
        report["source_binding"] = source_binding()
        allowed = Path(root).resolve(strict=True)
        if not allowed.is_dir():
            raise ValueError("explicit existing caller directory required")
        documents = deepcopy(documents)
        report["input_sha256"] = digest(documents)
        if not isinstance(documents, dict):
            raise ValueError("bundle must be an object")
        adapt(original.validate_bundle(documents), "")
        for kind, document in documents.items():
            if kind in original.KINDS:
                node(document, "/" + kind, 0)
            elif kind == "trace-events" and isinstance(document, list):
                for index, event in enumerate(document):
                    node(event, "/trace-events/" + str(index), 0)
        if not errors:
            # Preserve 0.1.0's direct cross-record/manifest associations and
            # protocol/dependency bindings, after strict bounded preflight.
            adapt(original.validate_bundle(documents, root=allowed), "")
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, OverflowError, RecursionError):
        fail("closure.input", "", "Invalid input, unavailable source binding or unsupported recursive data")
    report.update(valid=not errors, closure_complete=not errors, manifest_count=len(visited),
                  manifest_bytes=total_bytes, manifest_references=references,
                  errors=sorted(errors, key=lambda error: (error["path"], error["code"], error["message"])))
    return report
