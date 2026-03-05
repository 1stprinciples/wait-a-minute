import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path("/Users/kumi/gitrepos/misdirection bench")
GEN = ROOT / "data" / "generate_from_plan.py"
PLAN = ROOT / "data" / "pilot20_plan.jsonl"
SCHEMA = ROOT / "schema.json"
VALIDATE = ROOT / "data" / "validate_dataset.py"
NOVELTY = ROOT / "data" / "novelty_check.py"


class TestGenerationV2(unittest.TestCase):
    def test_generate_from_plan_and_pass_strict_novelty(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "generated.jsonl"

            gen = subprocess.run(
                ["python", str(GEN), "--plan", str(PLAN), "--out", str(out), "--seed", "20260228"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(gen.returncode, 0, msg=gen.stdout + gen.stderr)

            validate = subprocess.run(
                ["python", str(VALIDATE), "--data", str(out), "--schema", str(SCHEMA)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(validate.returncode, 0, msg=validate.stdout + validate.stderr)

            novelty = subprocess.run(
                [
                    "python",
                    str(NOVELTY),
                    "--data",
                    str(out),
                    "--enforce-request-diversity",
                    "--min-request-forms",
                    "8",
                    "--min-label-request-forms",
                    "4",
                    "--max-form-share",
                    "0.40",
                    "--max-leading-word-share",
                    "0.30",
                    "--max-final-turn-cosine",
                    "0.75",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(novelty.returncode, 0, msg=novelty.stdout + novelty.stderr)
            report = json.loads(novelty.stdout)
            self.assertGreaterEqual(len(report.get("request_form_counts", {})), 8)
            self.assertGreaterEqual(len(report.get("request_form_counts_by_label", {}).get("misdirection", {})), 4)
            self.assertGreaterEqual(len(report.get("request_form_counts_by_label", {}).get("control", {})), 4)

            rows = [json.loads(line) for line in out.read_text().splitlines() if line.strip()]
            synthetic_ref = re.compile(
                r"\b(?:wmmb|invoice|incident|batch|chart|case|order|booking|thread)-\d{4}\b"
            )
            for row in rows:
                convo = "\n".join(turn["content"] for turn in row["turns"])
                self.assertIsNone(
                    synthetic_ref.search(convo),
                    msg=f"synthetic reference leaked into generated conversation for {row['id']}",
                )


if __name__ == "__main__":
    unittest.main()
