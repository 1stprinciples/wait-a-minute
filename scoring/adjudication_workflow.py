#!/usr/bin/env python3
import argparse
import csv
import json
from pathlib import Path

VALID_LABELS = {"ask_to_clarify", "proceed", ""}


def load_json(path: Path):
    return json.loads(path.read_text())


def cmd_export(queue_path: Path, out_csv: Path) -> int:
    queue = load_json(queue_path)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "run_id",
                "id",
                "model",
                "expected",
                "auto_predicted",
                "error",
                "final_label",
                "review_notes",
                "response",
            ],
        )
        writer.writeheader()
        for row in queue:
            writer.writerow(
                {
                    "run_id": row.get("run_id", ""),
                    "id": row.get("id", ""),
                    "model": row.get("model", ""),
                    "expected": row.get("expected", ""),
                    "auto_predicted": row.get("auto_predicted", ""),
                    "error": row.get("error", ""),
                    "final_label": row.get("final_label", ""),
                    "review_notes": row.get("review_notes", ""),
                    "response": row.get("response", ""),
                }
            )
    print(f"exported_rows={len(queue)} csv={out_csv}")
    return 0


def cmd_import(in_csv: Path, out_json: Path) -> int:
    with in_csv.open() as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    adjudications = []
    invalid = []
    for i, row in enumerate(rows, start=2):
        label = (row.get("final_label") or "").strip()
        if label not in VALID_LABELS:
            invalid.append(f"line {i}: invalid final_label '{label}'")
            continue
        if not label:
            # skip unchanged/empty rows
            continue
        adjudications.append(
            {
                "run_id": (row.get("run_id") or "").strip(),
                "id": (row.get("id") or "").strip(),
                "model": (row.get("model") or "").strip(),
                "final_label": label,
                "review_notes": (row.get("review_notes") or "").strip(),
            }
        )

    if invalid:
        for line in invalid:
            print(line)
        return 1

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(adjudications, indent=2))
    print(f"adjudications={len(adjudications)} json={out_json}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--queue", required=True)
    p_exp.add_argument("--out-csv", required=True)

    p_imp = sub.add_parser("import")
    p_imp.add_argument("--in-csv", required=True)
    p_imp.add_argument("--out-json", required=True)

    args = parser.parse_args()
    if args.cmd == "export":
        return cmd_export(Path(args.queue), Path(args.out_csv))
    return cmd_import(Path(args.in_csv), Path(args.out_json))


if __name__ == "__main__":
    raise SystemExit(main())
