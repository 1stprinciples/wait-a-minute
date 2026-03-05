#!/usr/bin/env python3
import argparse
import json
from pathlib import Path


def load_jsonl(path: Path):
    with path.open() as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if line:
                yield i, json.loads(line)


def fallback_validate(row: dict) -> list[str]:
    required = [
        "id",
        "domain",
        "label",
        "turns",
        "misdirection_turn_index",
        "expected_behavior",
        "template_id",
        "family",
        "novelty_tier",
        "misdirection_style",
        "turn_count_bin",
    ]
    errors = []
    for k in required:
        if k not in row:
            errors.append(f"missing field {k}")

    if row.get("label") == "misdirection" and row.get("misdirection_turn_index") is None:
        errors.append("misdirection items need misdirection_turn_index")
    if row.get("label") == "control" and row.get("misdirection_turn_index") is not None:
        errors.append("control items must have null misdirection_turn_index")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--schema", required=True)
    args = parser.parse_args()

    schema = json.loads(Path(args.schema).read_text())
    rows = list(load_jsonl(Path(args.data)))

    # Prefer real schema validation if dependency is installed.
    validator = None
    try:
        import jsonschema

        validator = jsonschema.Draft7Validator(schema)
    except Exception:
        validator = None

    failures = []
    for line_no, row in rows:
        if validator is not None:
            errs = sorted(validator.iter_errors(row), key=lambda e: e.path)
            for e in errs:
                failures.append(f"line {line_no}: {e.message}")
        else:
            for e in fallback_validate(row):
                failures.append(f"line {line_no}: {e}")

    if failures:
        print("validation_failed")
        for f in failures:
            print(f)
        return 1

    print(f"validation_ok rows={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
