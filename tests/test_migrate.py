import tempfile
import unittest
from pathlib import Path

import duckdb

from storage.migrate import apply_migrations


class MigrateTests(unittest.TestCase):
    def test_apply_migrations_updates_schema_version_and_data(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            db_path = temp_path / "warehouse.duckdb"
            migrations_dir = temp_path / "migrations"
            migrations_dir.mkdir()

            (migrations_dir / "001_create_demo.sql").write_text(
                "CREATE TABLE demo (id INTEGER);",
                encoding="utf-8",
            )
            (migrations_dir / "002_seed_demo.sql").write_text(
                "INSERT INTO demo VALUES (1);",
                encoding="utf-8",
            )

            result = apply_migrations(db_path=db_path, migrations_dir=migrations_dir)

            self.assertEqual(result["current_version"], 2)
            self.assertEqual([item["version"] for item in result["applied"]], [1, 2])

            conn = duckdb.connect(str(db_path))
            try:
                count = conn.execute("SELECT COUNT(*) FROM demo").fetchone()[0]
            finally:
                conn.close()
            self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
