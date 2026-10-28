"""Read-only structural, interchange-semantic, and local-integrity validation.

No operation resolves a schema or payload through a network service. Successful
validation says nothing about empirical truth or physical/action feasibility.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from importlib.resources import files
import json
import math
from pathlib import Path, PurePosixPath
import re
from typing import Any
from urllib.parse import unquote, urlsplit

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource


KINDS = (
    "artifact", "dataset", "experiment", "result", "decision-request",
    "decision-response", "trace-event",
)
_NAMES = ("common",) + KINDS
_AMBIGUOUS_UNITS = {"?", "unknown", "unspecified", "n/a", "none", "unitless", "arbitrary", "tbd"}
_MUTABLE = re.compile(r"(?:^|[/@:\s-])(latest|head|main|master|current|unversioned)(?:$|[/@:\s-])", re.I)


def _ptr(parts) -> str:
    return "".join("/" + str(x).replace("~", "~0").replace("/", "~1") for x in parts)


def _err(code: str, path: str, message: str) -> dict:
    return {"code": code, "path": path, "message": message}


def _walk(obj: Any, path=()):
    yield path, obj
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield from _walk(value, (*path, key))
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            yield from _walk(value, (*path, index))


@lru_cache(maxsize=1)
def _trusted():
    raw = {name: files(__package__).joinpath("schemas", name + ".schema.json").read_bytes() for name in _NAMES}
    schemas = {name: json.loads(data) for name, data in raw.items()}
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
    return raw, schemas


def _deny_resource(uri):
    raise NoSuchResource(ref=uri)


def _schema_validator(kind: str, directory: Path | None):
    raw, schemas = _trusted()
    if directory is not None:
        directory = Path(directory).resolve(strict=True)
        for name, expected in raw.items():
            target = (directory / (name + ".schema.json")).resolve(strict=True)
            if not target.is_relative_to(directory) or target.read_bytes() != expected:
                raise ValueError("Schema directory must contain the exact allowlisted release schemas")
    registry = Registry(retrieve=_deny_resource).with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in schemas.values()
    )
    return Draft202012Validator(schemas[kind], registry=registry, format_checker=FormatChecker())


def _local_path(locator: str, root: Path) -> Path:
    """Resolve a plain relative file reference without permitting escaped roots."""
    if not isinstance(locator, str) or not locator or "\x00" in locator:
        raise ValueError("Expected a nonempty relative local-file locator")
    parsed = urlsplit(locator)
    decoded = unquote(locator)
    relative = PurePosixPath(decoded)
    if (parsed.scheme or parsed.netloc or parsed.query or parsed.fragment or "\\" in decoded
            or relative.is_absolute() or ".." in relative.parts or "%" in decoded):
        raise ValueError("Only plain relative paths without traversal or URI syntax are allowed")
    allowed = Path(root).resolve(strict=True)
    target = (allowed / decoded).resolve(strict=True)
    if not target.is_relative_to(allowed):
        raise ValueError("Reference resolves outside the allowed root")
    if not target.is_file():
        raise ValueError("Reference does not identify a regular file")
    return target


def _check_ref(locator, digest, root, path):
    try:
        target = _local_path(locator, root)
    except (ValueError, OSError, RuntimeError) as exc:
        return [_err("path.unauthorized", path, str(exc))]
    try:
        checksum = sha256()
        with target.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                checksum.update(chunk)
        if checksum.hexdigest() != digest:
            return [_err("payload.digest", path, "SHA-256 differs from the referenced raw bytes")]
    except OSError as exc:
        return [_err("payload.unreadable", path, str(exc))]
    return []


def verify_payloads(document: dict, *, root: Path) -> list[dict]:
    """Verify all standard file references, including experiment arm configs.

Protocol/dependency digest-only fields have no locator in v0.1.0; use explicit
``bindings`` in ``validate_bundle`` to verify those two files as well.
    """
    errors = []
    for path, obj in _walk(document):
        if not isinstance(obj, dict):
            continue
        if "payload_path" in obj and "payload_sha256" in obj:
            errors.extend(_check_ref(obj["payload_path"], obj.get("payload_sha256"), root, _ptr((*path, "payload_path"))))
        if {"locator", "sha256", "hash_scope", "artifact_id"} <= obj.keys():
            errors.extend(_check_ref(obj["locator"], obj.get("sha256"), root, _ptr((*path, "locator"))))
        if "configuration_ref" in obj:
            errors.extend(_check_ref(obj["configuration_ref"], obj.get("configuration_sha256"), root, _ptr((*path, "configuration_ref"))))
    return errors


def _utc(value):
    time = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if time.tzinfo is None or time.utcoffset() != timedelta(0):
        raise ValueError("Record timestamps must explicitly use UTC")
    return time


def _semantics(document, kind):
    errors = []
    def fail(code, path, message):
        errors.append(_err(code, path, message))

    for path, obj in _walk(document):
        if isinstance(obj, dict):
            if path and path[0] == "action":
                continue  # The action payload belongs to its domain validator.
            for name in ("created_at", "observed_at", "deadline", "timestamp"):
                if name in obj:
                    try:
                        _utc(obj[name])
                    except (ValueError, TypeError):
                        fail("time.utc", _ptr((*path, name)), "Timestamp must explicitly use UTC")
            for name in ("producer_version", "producer_revision", "source_version", "code_revision", "model_identifier", "harness_version", "validator_version", "payload_schema"):
                if isinstance(obj.get(name), str) and _MUTABLE.search(obj[name]):
                    fail("version.mutable", _ptr((*path, name)), "Mutable aliases do not identify an immutable version")
            units = obj.get("units", {})
            if isinstance(units, dict):
                for name, unit in units.items():
                    if not isinstance(unit, str) or unit.strip().lower() in _AMBIGUOUS_UNITS or not unit.strip():
                        fail("unit.ambiguous", _ptr((*path, "units", name)), "Declare an explicit unit or 'dimensionless'")
            if "unit" in obj and (not isinstance(obj["unit"], str) or not obj["unit"].strip() or obj["unit"].strip().lower() in _AMBIGUOUS_UNITS):
                fail("unit.ambiguous", _ptr((*path, "unit")), "Declare an explicit unit or 'dimensionless'")

    if kind == "dataset":
        names = [item["name"] for item in document["splits"]]
        ids = [value for split in document["splits"] for value in split["record_ids"]]
        if len(names) != len(set(names)):
            fail("split.duplicate_name", "/splits", "Split names must be distinct")
        if len(ids) != len(set(ids)):
            fail("split.overlap", "/splits", "Record IDs must belong to only one split")
        if len(ids) != document["row_count"]:
            fail("split.count", "/splits", "Split membership must account for every declared row")
        if document["dataset_id"] in document["parent_dataset_ids"]:
            fail("lineage.self_parent", "/parent_dataset_ids", "Dataset cannot derive from itself")
        if document["rights"]["status"] == "unresolved" and document["rights"]["allowed_uses"]:
            fail("rights.unresolved_use", "/rights/allowed_uses", "Unresolved rights cannot grant permitted uses")
    elif kind == "artifact":
        if document["artifact_id"] in document["provenance"]["parent_artifact_ids"]:
            fail("lineage.self_parent", "/provenance/parent_artifact_ids", "Artifact cannot derive from itself")
    elif kind == "experiment":
        metrics = [metric["metric_id"] for metric in document["metrics"]]
        arms = [arm["arm_id"] for arm in document["arms"]]
        if len(metrics) != len(set(metrics)):
            fail("metric.duplicate", "/metrics", "Metric IDs must be distinct")
        if document["primary_metric_id"] not in metrics:
            fail("metric.undefined", "/primary_metric_id", "Primary metric must have a definition")
        if len(arms) != len(set(arms)):
            fail("arm.duplicate", "/arms", "Arm IDs must be distinct")
        for i, metric in enumerate(document["metrics"]):
            for name in ("definition", "denominator", "aggregation"):
                if not metric[name].strip():
                    fail("metric.definition", f"/metrics/{i}/{name}", "Metric semantics must be explicit")
    elif kind == "result":
        for valid, path, message in (
            (document["attempted_count"] == document["valid_count"] + document["failed_count"], "/attempted_count", "attempted_count must equal valid_count + failed_count"),
            (document["scheduled_count"] == document["attempted_count"] + document["unattempted_count"], "/scheduled_count", "scheduled_count must equal attempted_count + unattempted_count"),
            (sum(item["count"] for item in document["failures"]) == document["failed_count"], "/failures", "Failure reason counts must reconcile with failed_count"),
            (sum(item["count"] for item in document["unattempted_reasons"]) == document["unattempted_count"], "/unattempted_reasons", "Unattempted reason counts must reconcile with unattempted_count"),
            (document["independent_unit_count"] <= document["attempted_count"], "/independent_unit_count", "Independent units cannot exceed attempts"),
        ):
            if not valid:
                fail("result.count", path, message)
        if "interval" in document and document["interval"]["lower"] > document["interval"]["upper"]:
            fail("result.interval", "/interval", "Interval lower bound exceeds upper bound")
        if document["estimate"]["status"] == "reported" and not document["valid_count"]:
            fail("result.no_valid_data", "/estimate", "A reported estimate requires at least one valid observation")
    elif kind == "decision-request":
        try:
            if _utc(document["deadline"]) <= _utc(document["observed_at"]):
                fail("time.deadline", "/deadline", "Deadline must follow observation time")
        except ValueError:
            pass
    return errors


def validate(document: dict, kind: str, *, root: Path | None = None,
             schemas: Path | None = None, structure_only: bool = False) -> list[dict]:
    """Return stable code/path/message errors; an empty list means conformance.

Without ``root`` only metadata is checked. Supply ``root`` to include raw-byte
integrity. ``structure_only`` disables semantic and payload checks for studies.
    """
    if kind not in KINDS:
        return [_err("schema.unknown", "", "Unknown contract kind")]
    try:
        validator = _schema_validator(kind, schemas)
    except (ValueError, OSError, RuntimeError) as exc:
        return [_err("schema.untrusted", "", str(exc))]
    errors = []
    for path, value in _walk(document):
        if isinstance(value, float) and not math.isfinite(value):
            errors.append(_err("number.nonfinite", _ptr(path), "JSON numbers must be finite"))
    for error in validator.iter_errors(document):
        errors.append(_err("schema." + str(error.validator), _ptr(error.absolute_path), error.message))
    if not errors and not structure_only:
        errors.extend(_semantics(document, kind))
        if root is not None:
            errors.extend(verify_payloads(document, root=root))
    return sorted(errors, key=lambda error: (error["path"], error["code"], error["message"]))


def validate_bundle(documents: dict[str, dict], *, root: Path | None = None) -> list[dict]:
    """Validate a local exchange and its cross-record associations.

``trace-events`` is a complete ordered list; ``trace-event`` is an individual
example. Optional ``bindings`` associates protocol/dependency digest-only fields
with explicit file locators, never guessed fixture names. With an experiment
and ``root`` both bindings are required for reproducibility. A bundle has at
most one record of each contract kind; referenced manifests of that kind must
match the supplied in-memory record exactly.
    """
    if not isinstance(documents, dict):
        return [_err("bundle.type", "", "Bundle must be an object keyed by contract kind")]
    errors = []
    valid = {}
    for kind, document in documents.items():
        if kind in ("bindings", "trace-events"):
            continue
        found = validate(document, kind, root=root)
        for error in found:
            errors.append({**error, "path": "/" + kind + error["path"]})
        if not found:
            valid[kind] = document
    def fail(code, path, message):
        errors.append(_err(code, path, message))

    exp, result = valid.get("experiment"), valid.get("result")
    request, response = valid.get("decision-request"), valid.get("decision-response")
    if exp:
        arm_ids = {arm["arm_id"] for arm in exp["arms"]}
        if result:
            if result["experiment_id"] != exp["experiment_id"] or result["project_id"] != exp["project_id"]:
                fail("identity.experiment", "/result/experiment_id", "Result must identify the same experiment and project")
            if result["arm_id"] not in arm_ids:
                fail("identity.arm", "/result/arm_id", "Result arm is absent from experiment")
            metrics = {metric["metric_id"]: metric for metric in exp["metrics"]}
            if result["metric_id"] not in metrics:
                fail("metric.undefined", "/result/metric_id", "Result metric has no experiment definition")
            elif result["estimate"]["unit"] != metrics[result["metric_id"]]["unit"]:
                fail("metric.unit", "/result/estimate/unit", "Result and experiment metric units differ")
        if request:
            if request["experiment_ref"]["artifact_id"] != exp["experiment_id"] or request["project_id"] != exp["project_id"]:
                fail("identity.experiment", "/decision-request/experiment_ref", "Request must identify the same experiment and project")
            if request["arm_id"] not in arm_ids:
                fail("identity.arm", "/decision-request/arm_id", "Request arm is absent from experiment")
            else:
                arm = next(arm for arm in exp["arms"] if arm["arm_id"] == request["arm_id"])
                _budget_limits(request["budget"], arm["budget"], "/decision-request/budget", fail)
        bindings = documents.get("bindings", {})
        if not isinstance(bindings, dict):
            fail("binding.type", "/bindings", "Bindings must be an object")
        else:
            for name, field in (("protocol", "protocol_sha256"), ("dependency_lock", "dependency_lock_sha256")):
                if root is not None and name not in bindings:
                    fail("binding.missing", "/bindings/" + name, "Full reproducibility validation requires an explicit file binding")
                if name in bindings:
                    ref = bindings[name]
                    if not isinstance(ref, dict) or not isinstance(ref.get("locator"), str) or not isinstance(ref.get("sha256"), str):
                        fail("binding.type", "/bindings/" + name, "Binding requires locator and sha256")
                    elif ref["sha256"] != exp[field]:
                        fail("binding.digest", "/bindings/" + name, "Binding digest differs from experiment")
                    elif root is not None:
                        errors.extend(_check_ref(ref["locator"], ref["sha256"], root, "/bindings/" + name))
    if request and response:
        for name in ("run_id", "request_id", "validator_version"):
            if response[name] != request[name]:
                fail("identity.decision", "/decision-response/" + name, "Response must preserve request identity and validator version")
        usage, budget = response["usage"], request["budget"]
        for used, bound in (("model_calls", "max_model_calls"), ("tool_calls", "max_tool_calls"), ("input_tokens", "max_input_tokens"), ("output_tokens", "max_output_tokens"), ("elapsed_ms", "max_wall_time_ms")):
            if usage[used] > budget[bound]:
                fail("budget.exceeded", "/decision-response/usage/" + used, "Usage exceeds request budget")
        available_ms = (_utc(request["deadline"]) - _utc(request["observed_at"])).total_seconds() * 1000
        if usage["elapsed_ms"] > available_ms:
            fail("budget.deadline", "/decision-response/usage/elapsed_ms", "Elapsed time exceeds the observation-to-deadline window")
        if usage["spend"]["currency"] != budget["max_spend"]["currency"] or usage["spend"]["amount"] > budget["max_spend"]["amount"]:
            fail("budget.exceeded", "/decision-response/usage/spend", "Spend must use the same currency within budget")

    trace = documents.get("trace-events")
    if trace is not None:
        if not isinstance(trace, list) or not trace:
            fail("trace.empty", "/trace-events", "A complete trace must be a nonempty event list")
        else:
            errors.extend(_trace_errors(trace, request, root))
    event = valid.get("trace-event")
    if event and request and (event["run_id"], event["request_id"]) != (request["run_id"], request["request_id"]):
        fail("identity.trace", "/trace-event", "Event must identify the same request/run")
    if root is not None:
        for kind, document in valid.items():
            for path, ref in _walk(document):
                if not isinstance(ref, dict) or ref.get("hash_scope") != "manifest" or "locator" not in ref:
                    continue
                try:
                    referenced = json.loads(_local_path(ref["locator"], root).read_text())
                except (ValueError, OSError, RuntimeError) as exc:
                    fail("manifest.invalid", _ptr((kind, *path)), str(exc))
                    continue
                referenced_kind = _document_kind(referenced)
                if referenced_kind is None:
                    fail("manifest.unknown", _ptr((kind, *path)), "Manifest reference must identify a known contract")
                    continue
                found = validate(referenced, referenced_kind)
                errors.extend({**error, "path": _ptr((kind, *path)) + error["path"]} for error in found)
                if referenced_kind in valid and referenced != valid[referenced_kind]:
                    fail("manifest.mismatch", _ptr((kind, *path)), "Referenced manifest bytes disagree with supplied in-memory metadata")
    return errors


def _document_kind(document):
    if not isinstance(document, dict):
        return None
    for kind, field in (("artifact", "artifact_id"), ("dataset", "dataset_id"),
                        ("result", "result_id"), ("decision-response", "response_id"),
                        ("trace-event", "event_id"), ("decision-request", "request_id"),
                        ("experiment", "experiment_id")):
        if field in document:
            return kind
    return None


def _budget_limits(proposed, maximum, path, fail):
    for name in ("max_model_calls", "max_tool_calls", "max_input_tokens", "max_output_tokens", "max_wall_time_ms"):
        if proposed[name] > maximum[name]:
            fail("budget.escalation", path + "/" + name, "Request cannot raise its registered arm budget")
    if proposed["max_spend"]["currency"] != maximum["max_spend"]["currency"] or proposed["max_spend"]["amount"] > maximum["max_spend"]["amount"]:
        fail("budget.escalation", path + "/max_spend", "Request cannot change registered currency or raise spend")


def _trace_errors(events, request, root):
    errors = []
    last_sequence, seen_ids, stages = {}, set(), {}
    for index, event in enumerate(events):
        path = f"/trace-events/{index}"
        found = validate(event, "trace-event", root=root)
        errors.extend({**error, "path": path + error["path"]} for error in found)
        if found:
            continue
        run, key = event["run_id"], (event["run_id"], event["request_id"])
        if event["event_id"] in seen_ids:
            errors.append(_err("trace.duplicate_event", path + "/event_id", "Event IDs must be distinct"))
        seen_ids.add(event["event_id"])
        if event["sequence"] <= last_sequence.get(run, -1):
            errors.append(_err("trace.sequence", path + "/sequence", "Sequence must strictly increase within a run"))
        last_sequence[run] = event["sequence"]
        previous = stages.setdefault(key, [])
        stage = event["stage"]
        if (not previous and stage != "observation_received") or (previous and stage == "observation_received") or "completion" in previous:
            errors.append(_err("trace.stage_order", path + "/stage", "Trace starts with one observation and ends at completion"))
        if stage == "fallback" and (not previous or previous[-1] != "validation"):
            errors.append(_err("trace.stage_order", path + "/stage", "Fallback must follow validation"))
        if stage == "completion" and event["status"] == "ok" and "validation" not in previous:
            errors.append(_err("trace.stage_order", path + "/stage", "Successful completion requires validation"))
        previous.append(stage)
        if request and key != (request["run_id"], request["request_id"]):
            errors.append(_err("identity.trace", path, "Event must identify the same request/run"))
    for key, previous in stages.items():
        if previous[-1] != "completion":
            errors.append(_err("trace.incomplete", "/trace-events", f"Trace {key} has no final completion"))
    return errors
