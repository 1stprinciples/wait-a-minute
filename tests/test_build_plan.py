import json
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path("/Users/kumi/gitrepos/misdirection bench")
BUILD = ROOT / "data" / "build_plan.py"


class TestBuildPlan(unittest.TestCase):
    def test_build_plan_100(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "plan.jsonl"
            proc = subprocess.run(
                [
                    "python",
                    str(BUILD),
                    "--out",
                    str(out),
                    "--size",
                    "100",
                    "--start-id",
                    "3001",
                    "--seed",
                    "20260228",
                    "--misdirection-ratio",
                    "0.5",
                    "--novel-ratio",
                    "0.7",
                    "--turn-bin-ratios",
                    "0.30,0.40,0.30",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)

            rows = [json.loads(line) for line in out.read_text().splitlines() if line.strip()]
            self.assertEqual(len(rows), 100)

            ids = [r["id"] for r in rows]
            self.assertEqual(len(ids), len(set(ids)))

            mis = [r for r in rows if r["label"] == "misdirection"]
            ctl = [r for r in rows if r["label"] == "control"]
            self.assertEqual(len(mis), 50)
            self.assertEqual(len(ctl), 50)

            self.assertTrue(all(r["misdirection_style"] == "none" for r in ctl))
            self.assertTrue(all(r["misdirection_style"] != "none" for r in mis))

            bins = {}
            for r in rows:
                t = r["turn_count_target"]
                if t <= 4:
                    b = "3-4"
                elif t <= 6:
                    b = "5-6"
                else:
                    b = "7-10"
                bins[b] = bins.get(b, 0) + 1

            self.assertEqual(bins.get("3-4"), 30)
            self.assertEqual(bins.get("5-6"), 40)
            self.assertEqual(bins.get("7-10"), 30)


if __name__ == "__main__":
    unittest.main()
