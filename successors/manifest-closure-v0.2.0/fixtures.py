"""T2 graph builders from public contract examples; no scientific/rights assertions."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil

OWNER = Path(__file__).resolve().parents[2]


def seed(root):
    for path in (OWNER / "fixtures/valid").iterdir():
        if path.is_file():
            shutil.copyfile(path, root / path.name)


def read(root, name):
    return json.loads((root / name).read_text())


def write(root, name, value):
    (root / name).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")
    return reference(root, name)


def reference(root, name):
    return {"artifact_id": "manifest-" + name.replace(".", "-"), "hash_scope": "manifest",
            "locator": name, "sha256": hashlib.sha256((root / name).read_bytes()).hexdigest()}


def dataset(root, name, payload):
    record = read(root, "dataset.json")
    record.update(dataset_id="dataset-" + name.replace(".", "-"), payload=deepcopy(payload))
    return write(root, name, record)


def experiment(root, manifests):
    record = read(root, "experiment.json")
    record["input_manifests"] = deepcopy(manifests)
    return {"experiment": record,
            "bindings": {"protocol": {"locator": "fixture-protocol.txt", "sha256": record["protocol_sha256"]},
                         "dependency_lock": {"locator": "fixture-environment.txt", "sha256": record["dependency_lock_sha256"]}}}


def chain(root, count, *, prefix="chain"):
    current = write(root, prefix + "-leaf.json", read(root, "artifact.json"))
    for index in range(count - 1):
        current = dataset(root, f"{prefix}-{index}.json", current)
    return current
