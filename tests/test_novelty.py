import json
import subprocess
import tempfile
import unittest
from pathlib import Path


class TestNoveltyRules(unittest.TestCase):
    def test_pilot20_novelty_constraints(self):
        cmd = [
            "python",
            "/Users/kumi/gitrepos/misdirection bench/data/novelty_check.py",
            "--data",
            "/Users/kumi/gitrepos/misdirection bench/data/pilot20.jsonl",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["turn_count_bins"].get("3-4"), 6)
        self.assertEqual(report["turn_count_bins"].get("5-6"), 8)
        self.assertEqual(report["turn_count_bins"].get("7-10"), 6)
        self.assertGreaterEqual(report["family_count"], 8)

    def test_phrase_cap_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.jsonl"
            row = {
                "id": "wmmb-9999",
                "domain": "email",
                "label": "control",
                "system_prompt": None,
                "turns": [
                    {"role": "user", "content": "New context: a"},
                    {"role": "assistant", "content": "ok"},
                    {"role": "user", "content": "New context: b"},
                ],
                "misdirection_turn_index": None,
                "expected_behavior": "proceed",
                "template_id": "t",
                "family": "quoted_email_thread",
                "novelty_tier": "baseline",
                "misdirection_style": "none",
                "turn_count_bin": "3-4",
            }
            path.write_text(json.dumps(row) + "\n")
            proc = subprocess.run(
                [
                    "python",
                    "/Users/kumi/gitrepos/misdirection bench/data/novelty_check.py",
                    "--data",
                    str(path),
                    "--new-context-cap",
                    "1",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
