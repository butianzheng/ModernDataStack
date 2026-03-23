import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.build_windows_offline_bundle import (
    DEFAULT_WINDOWS_REQUIREMENTS_FILE,
    build_windows_bundle,
    build_windows_wheelhouse,
)


class BuildWindowsOfflineBundleTests(unittest.TestCase):
    def test_build_windows_bundle_skip_wheels_creates_expected_structure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir) / "bundle_windows"
            result = build_windows_bundle(output_dir=output_dir, force=False, skip_wheels=True)

            self.assertFalse(result["wheelhouse_built"])
            self.assertEqual(result["target_os"], "windows")
            self.assertEqual(result["target_platform"], "win_amd64")
            self.assertEqual(result["target_python_version"], "3.12")
            self.assertTrue(Path(result["archive"]).is_file())
            self.assertTrue((output_dir / "install_offline_bundle.bat").is_file())
            self.assertTrue((output_dir / "install_offline_bundle.ps1").is_file())
            self.assertTrue((output_dir / "project" / "scripts" / "bootstrap_env.bat").is_file())
            self.assertTrue((output_dir / "project" / "scripts" / "bootstrap_env.ps1").is_file())
            self.assertTrue((output_dir / "project" / "docs" / "windows_offline_bundle_usage_guide.md").is_file())
            self.assertTrue((output_dir / "wheelhouse").is_dir())

            manifest = (output_dir / "bundle_manifest.json").read_text(encoding="utf-8")
            self.assertIn('"target_os": "windows"', manifest)
            self.assertIn('"install_entry": "install_offline_bundle.bat"', manifest)
            self.assertIn('"install_entry_powershell": "install_offline_bundle.ps1"', manifest)

    def test_cli_entrypoint_supports_direct_script_execution_with_skip_wheels(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir) / "bundle_windows_cli"
            cmd = [
                sys.executable,
                "scripts/build_windows_offline_bundle.py",
                "--skip-wheels",
                "--output-dir",
                str(output_dir),
                "--json",
            ]
            result = subprocess.run(
                cmd,
                cwd=Path(__file__).resolve().parent.parent,
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["target_os"], "windows")
            self.assertEqual(payload["output_dir"], str(output_dir))
            self.assertTrue((output_dir / "install_offline_bundle.bat").is_file())
            self.assertTrue((output_dir / "install_offline_bundle.ps1").is_file())

    def test_build_windows_wheelhouse_uses_windows_py312_requirements_by_default(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            wheelhouse_dir = Path(temp_dir) / "wheelhouse"
            with mock.patch("scripts.build_windows_offline_bundle.subprocess.run") as mock_run:
                build_windows_wheelhouse(
                    wheelhouse_dir=wheelhouse_dir,
                    target_platform="win_amd64",
                    target_python_version="3.12",
                )

            cmd = mock_run.call_args.kwargs["args"] if "args" in mock_run.call_args.kwargs else mock_run.call_args.args[0]
            self.assertIn(str(DEFAULT_WINDOWS_REQUIREMENTS_FILE), cmd)


if __name__ == "__main__":
    unittest.main()
