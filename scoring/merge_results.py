#!/usr/bin/env python3
import argparse
import json
from pathlib import Path


def load_jsonl(path: Path):
    with path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", nargs="+", required=True, help="Input result JSONL files")
    parser.add_argument("--out", required=True, help="Merged JSONL output")
    args = parser.parse_args()

    merged = []
    for p in args.inputs:
        merged.extend(load_jsonl(Path(p)))

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with Path(args.out).open("w") as f:
        for row in merged:
            f.write(json.dumps(row) + "\n")

    print(f"merged_rows={len(merged)} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
