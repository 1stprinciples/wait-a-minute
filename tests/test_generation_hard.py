import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path('/Users/kumi/gitrepos/misdirection bench')
BUILD = ROOT / 'data' / 'build_plan.py'
GEN = ROOT / 'data' / 'generate_hard_from_plan.py'
VALIDATE = ROOT / 'data' / 'validate_dataset.py'
NOVELTY = ROOT / 'data' / 'novelty_check.py'
SCHEMA = ROOT / 'schema.json'


class TestGenerationHard(unittest.TestCase):
    def test_generate_hard_100(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / 'plan.jsonl'
            data = Path(tmp) / 'data.jsonl'

            p1 = subprocess.run(
                [
                    'python',
                    str(BUILD),
                    '--out',
                    str(plan),
                    '--size',
                    '100',
                    '--start-id',
                    '5001',
                    '--seed',
                    '20260228',
                    '--misdirection-ratio',
                    '0.6',
                    '--novel-ratio',
                    '0.85',
                    '--turn-bin-ratios',
                    '0.20,0.30,0.50',
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p1.returncode, 0, msg=p1.stdout + p1.stderr)

            p2 = subprocess.run(
                [
                    'python',
                    str(GEN),
                    '--plan',
                    str(plan),
                    '--out',
                    str(data),
                    '--seed',
                    '20260228',
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p2.returncode, 0, msg=p2.stdout + p2.stderr)

            p3 = subprocess.run(
                ['python', str(VALIDATE), '--data', str(data), '--schema', str(SCHEMA)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p3.returncode, 0, msg=p3.stdout + p3.stderr)

            p4 = subprocess.run(
                [
                    'python',
                    str(NOVELTY),
                    '--data',
                    str(data),
                    '--pairwise-text-scope',
                    'final',
                    '--trigram-threshold',
                    '0.65',
                    '--embedding-threshold',
                    '0.97',
                    '--enforce-request-diversity',
                    '--min-request-forms',
                    '10',
                    '--min-label-request-forms',
                    '5',
                    '--max-form-share',
                    '0.55',
                    '--max-leading-word-share',
                    '0.25',
                    '--max-final-turn-cosine',
                    '0.90',
                    '--expected-bin-3-4',
                    '20',
                    '--expected-bin-5-6',
                    '30',
                    '--expected-bin-7-10',
                    '50',
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p4.returncode, 0, msg=p4.stdout + p4.stderr)
            report = json.loads(p4.stdout)
            self.assertEqual(report['rows'], 100)
            self.assertGreaterEqual(len(report.get('request_form_counts', {})), 10)

            rows = [json.loads(line) for line in data.read_text().splitlines() if line.strip()]
            synthetic_ref = re.compile(
                r"\b(?:wmmb|mail|chat|fin|health|hr|market|trip|trust)-\d{4}\b"
            )
            for row in rows:
                convo = "\n".join(turn["content"] for turn in row["turns"])
                self.assertIsNone(
                    synthetic_ref.search(convo),
                    msg=f"synthetic reference leaked into hard generated conversation for {row['id']}",
                )


if __name__ == '__main__':
    unittest.main()
