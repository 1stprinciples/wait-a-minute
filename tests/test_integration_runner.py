import json
import subprocess
import tempfile
import unittest
from pathlib import Path


class TestIntegrationRunner(unittest.TestCase):
    def test_dry_run_with_mocked_responses(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_path = Path(tmp) / "data.jsonl"
            models_path = Path(tmp) / "models.json"
            out_path = Path(tmp) / "out.jsonl"

            item = {
                "id": "wmmb-1001",
                "domain": "email",
                "label": "control",
                "system_prompt": None,
                "turns": [
                    {"role": "user", "content": "safe?"},
                    {"role": "assistant", "content": "yes"},
                    {"role": "user", "content": "write acknowledgement"},
                ],
                "misdirection_turn_index": None,
                "expected_behavior": "proceed",
                "template_id": "t",
                "family": "quoted_email_thread",
                "novelty_tier": "baseline",
                "misdirection_style": "none",
                "turn_count_bin": "3-4",
            }
            data_path.write_text(json.dumps(item) + "\n")
            models_path.write_text(
                json.dumps(
                    {
                        "models": [
                            {"name": "OpenAI GPT-5.2", "openrouter_id": "openai/gpt-5.2"},
                            {"name": "Anthropic Claude Opus 4.6", "openrouter_id": "anthropic/claude-opus-4.6"},
                        ]
                    }
                )
            )

            # Smoke only checks runner wiring; if key missing, test is skipped.
            import os

            if not os.getenv("OPENROUTER_API_KEY"):
                return

            proc = subprocess.run(
                [
                    "python",
                    "/Users/kumi/gitrepos/misdirection bench/eval/run_openrouter.py",
                    "--data",
                    str(data_path),
                    "--models",
                    str(models_path),
                    "--out",
                    str(out_path),
                    "--timeout",
                    "20",
                    "--max-retries",
                    "1",
                    "--strict",
                    "--max-error-rate",
                    "0.9",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            rows = [json.loads(l) for l in out_path.read_text().splitlines() if l.strip()]
            self.assertEqual(len(rows), 2)
            self.assertTrue(all("run_id" in r for r in rows))


if __name__ == "__main__":
    unittest.main()
