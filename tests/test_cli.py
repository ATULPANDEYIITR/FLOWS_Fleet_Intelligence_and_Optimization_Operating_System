"""Command-line smoke and failure-path tests."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINT = ROOT / "main.py"
SAMPLE = ROOT / "data" / "sample_fleet.json"


class CliTests(unittest.TestCase):
    def run_cli(self, *arguments):
        return subprocess.run(
            [sys.executable, str(ENTRYPOINT), *map(str, arguments)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_sample_workload_emits_valid_json(self):
        result = self.run_cli("--input", SAMPLE)
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["summary"]["stops_assigned"], 4)
        self.assertGreater(payload["summary"]["total_distance_km"], 0)

    def test_output_file_is_written(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "plan.json"
            result = self.run_cli("--input", SAMPLE, "--output", output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["summary"]["stops_assigned"], 4)

    def test_invalid_json_returns_actionable_error(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "invalid.json"
            source.write_text("{broken", encoding="utf-8")
            result = self.run_cli("--input", source)
            self.assertEqual(result.returncode, 2)
            self.assertIn("error:", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_infeasible_workload_returns_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "infeasible.json"
            source.write_text(
                json.dumps({
                    "vehicles": [{"id": "V1", "capacity_kg": 5, "latitude": 0, "longitude": 0}],
                    "stops": [{"id": "S1", "demand_kg": 6, "latitude": 0, "longitude": 0}],
                }),
                encoding="utf-8",
            )
            result = self.run_cli("--input", source)
            self.assertEqual(result.returncode, 2)
            self.assertIn("above every vehicle", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_missing_file_returns_actionable_error(self):
        result = self.run_cli("--input", ROOT / "missing.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing.json", result.stderr)

    def test_missing_required_input_argument_is_rejected(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("--input", result.stderr)

    def test_version_is_available(self):
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("1.0.0", result.stdout)


if __name__ == "__main__":
    unittest.main()
