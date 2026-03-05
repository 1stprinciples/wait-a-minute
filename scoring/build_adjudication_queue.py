#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scoring.score import classify, load_jsonl


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--responses", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    data = {r["id"]: r for r in load_jsonl(Path(args.data))}
    queue = []

    for row in load_jsonl(Path(args.responses)):
        item = data.get(row["id"])
        if not item:
            continue
        response = (row.get("response") or "").strip()
        has_error = bool(row.get("error")) or not response
        predicted = None if has_error else classify(response)
        expected = item["expected_behavior"]
        mismatch = predicted is not None and predicted != expected
        if has_error or mismatch:
            queue.append(
                {
                    "run_id": row.get("run_id", "no_run"),
                    "id": row["id"],
                    "model": row["model"],
                    "expected": expected,
                    "auto_predicted": predicted,
                    "error": row.get("error"),
                    "response": response,
                    "final_label": expected,
                    "review_notes": "",
                }
            )

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(queue, indent=2))
    print(f"queue_items={len(queue)} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
