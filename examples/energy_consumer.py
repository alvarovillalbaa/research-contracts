"""EN-03 consumer: inspect a published synthetic site-bus artifact."""

import csv
import json
from pathlib import Path

from research_contracts import validate, verify_payloads


def main():
    root = Path(__file__).resolve().parent / "data"
    manifest = json.loads((root / "energy-artifact.json").read_text())
    errors = validate(manifest, "artifact")
    errors += verify_payloads(manifest, root=root)
    if errors:
        raise SystemExit(json.dumps(errors, indent=2))
    if manifest["project_id"] != "EN-03":
        raise SystemExit("Consumer expects an EN-03 site artifact.")
    if manifest["units"] != {"load_kw": "kW", "pv_kw": "kW", "wind_kw": "kW", "grid_import_kw": "kW", "interval_hours": "h"}:
        raise SystemExit("Consumer requires the declared site-bus units.")
    with (root / manifest["payload_path"]).open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    delivered_kwh = 0.0
    for row in rows:
        load, pv, wind, imported, hours = (float(row[field]) for field in ("load_kw", "pv_kw", "wind_kw", "grid_import_kw", "interval_hours"))
        if min(load, pv, wind, imported, hours) < 0 or hours == 0:
            raise SystemExit("Consumer requires nonnegative power and positive duration.")
        if abs(pv + wind + imported - load) > 1e-9:
            raise SystemExit("Site-bus power does not balance.")
        delivered_kwh += load * hours
    print(json.dumps({"consumer": "EN-03", "artifact_id": manifest["artifact_id"], "intervals": len(rows), "delivered_kwh": delivered_kwh, "evidence_class": manifest["evidence_class"]}, sort_keys=True))


if __name__ == "__main__":
    main()
