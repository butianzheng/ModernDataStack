import unittest

import duckdb
import pandas as pd

from ingestion.base.schema_sync import SchemaSync, SchemaTypeChangeError


class SchemaSyncTests(unittest.TestCase):
    def test_promote_numeric_type_change(self):
        conn = duckdb.connect(":memory:")
        try:
            conn.execute("CREATE SCHEMA raw")
            sync = SchemaSync(conn, type_change_action="promote")

            sync.sync("raw", "demo_table", pd.DataFrame({"value": [1]}))
            changed = sync.sync("raw", "demo_table", pd.DataFrame({"value": [1.5]}))

            column_type = conn.execute(
                """
                SELECT data_type
                FROM information_schema.columns
                WHERE table_schema = 'raw' AND table_name = 'demo_table' AND column_name = 'value'
                """
            ).fetchone()[0]

            self.assertTrue(changed)
            self.assertEqual(column_type, "DOUBLE")
        finally:
            conn.close()

    def test_fail_on_type_change(self):
        conn = duckdb.connect(":memory:")
        try:
            conn.execute("CREATE SCHEMA raw")
            sync = SchemaSync(conn, type_change_action="fail")

            sync.sync("raw", "demo_table", pd.DataFrame({"value": [1]}))

            with self.assertRaises(SchemaTypeChangeError):
                sync.sync("raw", "demo_table", pd.DataFrame({"value": ["x"]}))
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
