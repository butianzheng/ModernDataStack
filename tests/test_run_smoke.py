import io
import json
import unittest
from contextlib import redirect_stdout
from unittest import mock

from ops import run_smoke


class RunSmokeTests(unittest.TestCase):
    def test_run_smoke_uses_pipeline_steps_for_summary(self):
        fake_pipeline = {
            "status": "completed",
            "steps": {
                "dbt_build": {"passed": True, "stats": {"PASS": 53}},
                "dbt_test": {"passed": True, "stats": {"PASS": 40}},
            },
        }

        with mock.patch("ops.run_smoke.run_healthcheck", return_value={"passed": True}), mock.patch(
            "ops.run_smoke.run_pipeline", return_value=fake_pipeline
        ), mock.patch("sys.argv", ["run_smoke.py", "--json"]):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                exit_code = run_smoke.main()

        self.assertEqual(exit_code, 0)
        output = buffer.getvalue()
        payload = json.loads(output[output.find("{"):])
        self.assertTrue(payload["healthcheck"]["passed"])
        self.assertTrue(payload["dbt_build"]["passed"])
        self.assertTrue(payload["dbt_test"]["passed"])
        self.assertEqual(payload["pipeline"]["status"], "completed")

    def test_run_smoke_stops_on_healthcheck_failure(self):
        with mock.patch("ops.run_smoke.run_healthcheck", return_value={"passed": False, "checks": []}), mock.patch(
            "ops.run_smoke.run_pipeline"
        ) as pipeline_mock, mock.patch("sys.argv", ["run_smoke.py", "--json"]):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                exit_code = run_smoke.main()

        self.assertEqual(exit_code, 1)
        pipeline_mock.assert_not_called()
        output = buffer.getvalue()
        payload = json.loads(output[output.find("{"):])
        self.assertFalse(payload["healthcheck"]["passed"])


if __name__ == "__main__":
    unittest.main()
