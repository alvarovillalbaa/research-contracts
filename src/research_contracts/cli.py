"""JSON reports on stdout; exit 0 for conformance, 1 for rejection, 2 for input errors."""

import argparse
import json
from pathlib import Path

from . import __version__, validate, validate_bundle, verify_payloads


KINDS = ("artifact", "dataset", "experiment", "result", "decision-request", "decision-response", "trace-event")


def read_json(path):
    def reject_constant(value):
        raise ValueError(f"Non-finite JSON number: {value}")

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=reject_constant, object_pairs_hook=unique_object)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("validate", help="Validate one declared contract")
    one.add_argument("manifest", type=Path)
    one.add_argument("--kind", choices=KINDS, required=True)
    one.add_argument("--root", type=Path, help="Also verify local payload bytes inside this root")
    one.add_argument("--schemas", type=Path, help="Allowlisted v0.1.0 schemas only")
    one.add_argument("--structure-only", action="store_true")
    payloads = commands.add_parser("verify-payloads", help="Verify local reference paths and raw-byte hashes")
    payloads.add_argument("manifest", type=Path)
    payloads.add_argument("--root", type=Path, required=True)
    bundle = commands.add_parser("validate-bundle", help="Validate linked documents, identities, budgets and trace order")
    bundle.add_argument("manifest", type=Path)
    bundle.add_argument("--root", type=Path)
    args = parser.parse_args(argv)
    try:
        document = read_json(args.manifest)
        if not isinstance(document, dict):
            raise ValueError("Top-level document must be an object")
        if args.command == "validate":
            errors = validate(document, args.kind, root=args.root, schemas=args.schemas, structure_only=args.structure_only)
            mode = "structure" if args.structure_only else "structure+semantics"
        elif args.command == "verify-payloads":
            errors = verify_payloads(document, root=args.root)
            mode = "payload-integrity"
        else:
            errors = validate_bundle(document, root=args.root)
            mode = "linked-contracts"
        report = {"validator_version": __version__, "valid": not errors, "mode": mode,
                  "payloads_checked": args.root is not None and not getattr(args, "structure_only", False), "errors": errors}
        print(json.dumps(report, indent=2, allow_nan=False))
        return 1 if errors else 0
    except (OSError, ValueError) as error:
        print(json.dumps({"valid": False, "errors": [{"code": "INPUT", "path": "/", "message": str(error)}]}))
        return 2
