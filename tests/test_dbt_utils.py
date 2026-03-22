import tempfile
import unittest
from pathlib import Path

from ops.dbt_utils import validate_dbt_docs_artifacts


class DbtUtilsTests(unittest.TestCase):
    def test_validate_dbt_docs_artifacts_detects_complete_set(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target_dir = Path(temp_dir)
            for filename in ["manifest.json", "catalog.json", "index.html"]:
                (target_dir / filename).write_text("{}", encoding="utf-8")

            result = validate_dbt_docs_artifacts(target_dir=str(target_dir))

            self.assertTrue(result["passed"])
            self.assertEqual(result["missing_artifacts"], [])

    def test_validate_dbt_docs_artifacts_detects_missing_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target_dir = Path(temp_dir)
            (target_dir / "manifest.json").write_text("{}", encoding="utf-8")

            result = validate_dbt_docs_artifacts(target_dir=str(target_dir))

            self.assertFalse(result["passed"])
            self.assertEqual(sorted(result["missing_artifacts"]), ["catalog", "index"])


if __name__ == "__main__":
    unittest.main()
