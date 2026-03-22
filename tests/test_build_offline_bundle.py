import tempfile
import unittest
from pathlib import Path

from scripts.build_offline_bundle import build_bundle


class BuildOfflineBundleTests(unittest.TestCase):
    def test_build_bundle_skip_wheels_creates_expected_structure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir) / "bundle"
            result = build_bundle(output_dir=output_dir, force=False, skip_wheels=True)

            self.assertFalse(result["wheelhouse_built"])
            self.assertTrue(Path(result["archive"]).is_file())
            self.assertTrue((output_dir / "install_offline_bundle.sh").is_file())
            self.assertTrue((output_dir / "project" / "README.md").is_file())
            self.assertTrue((output_dir / "project" / "conf" / "db2.yaml.example").is_file())
            self.assertTrue((output_dir / "project" / "docs" / "release_guide.md").is_file())
            self.assertTrue((output_dir / "project" / "docs" / "offline_bundle_usage_guide.md").is_file())
            self.assertTrue((output_dir / "wheelhouse").is_dir())

            bootstrap_env = (output_dir / "project" / "scripts" / "bootstrap_env.sh").read_text()
            self.assertIn('if [[ -n "${WHEELHOUSE_DIR}" ]]; then', bootstrap_env)
            self.assertIn('离线模式跳过 pip 升级', bootstrap_env)


if __name__ == "__main__":
    unittest.main()
