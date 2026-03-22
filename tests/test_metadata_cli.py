import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

import duckdb
import yaml

from ops import metadata_cli
from storage.init_db import init_db


def _write_yaml(path: Path, payload: dict):
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


class MetadataCliTests(unittest.TestCase):
    def test_validate_command_returns_json_and_refreshes_table(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir = temp_path / "conf"
            conf_dir.mkdir()
            db_path = temp_path / "warehouse.duckdb"

            _write_yaml(
                conf_dir / "runtime.yaml",
                {
                    "app": {"name": "offline-data-platform", "env": "test", "timezone": "Asia/Shanghai"},
                    "paths": {
                        "duckdb_file": str(db_path),
                        "log_dir": str(temp_path / "logs"),
                        "export_dir": str(temp_path / "exports"),
                    },
                    "pipeline": {
                        "default_job": "test",
                        "stop_on_dbt_test_fail": True,
                        "stop_on_quality_fail": False,
                    },
                    "schema_sync": {"on_type_change": "promote"},
                },
            )
            _write_yaml(
                conf_dir / "sources.yaml",
                {
                    "sources": [
                        {
                            "name": "orders",
                            "enabled": True,
                            "source_type": "db2",
                            "source_table": "ORDERS",
                            "raw_table": "raw_orders",
                            "load_mode": "full_refresh",
                            "primary_key": "ORDER_ID",
                        }
                    ]
                },
            )
            _write_yaml(conf_dir / "export.yaml", {"exports": []})
            _write_yaml(
                conf_dir / "quality_rules.yaml",
                {"quality_rules": {"row_count_checks": [], "metric_checks": [], "reconciliation_checks": []}},
            )
            _write_yaml(
                conf_dir / "domain_registry.yaml",
                {
                    "domains": [
                        {
                            "domain": "orders",
                            "source_name": "orders",
                            "stg_model": "stg_orders",
                            "mart_models": ["mart_contract_tracking"],
                            "is_core": True,
                        }
                    ]
                },
            )
            _write_yaml(
                conf_dir / "field_dictionary.yaml",
                {
                    "fields": [
                        {
                            "domain": "orders",
                            "raw_name": "ORDER_ID",
                            "canonical_name": "order_id",
                            "zh_name": "订单号",
                            "description": "订单唯一标识",
                            "required_level": "required",
                        }
                    ]
                },
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                conn = duckdb.connect(str(db_path))
                try:
                    conn.execute("CREATE TABLE raw.raw_orders AS SELECT 'ORD-1' AS ORDER_ID")
                finally:
                    conn.close()
                stdout = StringIO()
                with mock.patch("sys.argv", ["metadata_cli.py", "validate", "--json"]), redirect_stdout(stdout):
                    exit_code = metadata_cli.main()

            result = json.loads(stdout.getvalue())
            self.assertEqual(exit_code, 0)
            self.assertTrue(result["passed"])
            self.assertIsNotNone(result["refresh"])
            self.assertEqual(result["refresh"]["field_dictionary"]["row_count"], 1)
            self.assertEqual(result["refresh"]["coverage_summary"]["row_count"], 1)
            self.assertEqual(result["refresh"]["missing_fields"]["row_count"], 0)
            generated_dir = temp_path / "generated" / "metadata"
            self.assertTrue((generated_dir / "validate_latest.json").is_file())
            self.assertTrue((generated_dir / "validate_latest.txt").is_file())

    def test_validate_command_does_not_refresh_field_dictionary_when_blocking_exists(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir = temp_path / "conf"
            conf_dir.mkdir()
            db_path = temp_path / "warehouse.duckdb"

            _write_yaml(
                conf_dir / "runtime.yaml",
                {
                    "app": {"name": "offline-data-platform", "env": "test", "timezone": "Asia/Shanghai"},
                    "paths": {
                        "duckdb_file": str(db_path),
                        "log_dir": str(temp_path / "logs"),
                        "export_dir": str(temp_path / "exports"),
                    },
                    "pipeline": {
                        "default_job": "test",
                        "stop_on_dbt_test_fail": True,
                        "stop_on_quality_fail": False,
                    },
                    "schema_sync": {"on_type_change": "promote"},
                },
            )
            _write_yaml(
                conf_dir / "sources.yaml",
                {
                    "sources": [
                        {
                            "name": "orders",
                            "enabled": True,
                            "source_type": "db2",
                            "source_table": "ORDERS",
                            "raw_table": "raw_orders",
                            "load_mode": "full_refresh",
                            "primary_key": "ORDER_ID",
                        }
                    ]
                },
            )
            _write_yaml(conf_dir / "export.yaml", {"exports": []})
            _write_yaml(
                conf_dir / "quality_rules.yaml",
                {"quality_rules": {"row_count_checks": [], "metric_checks": [], "reconciliation_checks": []}},
            )
            _write_yaml(
                conf_dir / "domain_registry.yaml",
                {
                    "domains": [
                        {
                            "domain": "orders",
                            "source_name": "orders",
                            "stg_model": "stg_orders",
                            "mart_models": ["mart_contract_tracking"],
                            "is_core": True,
                        }
                    ]
                },
            )
            _write_yaml(
                conf_dir / "field_dictionary.yaml",
                {
                    "fields": [
                        {
                            "domain": "orders",
                            "raw_name": "ORDER_ID",
                            "canonical_name": "order_id",
                            "zh_name": "订单号",
                            "description": "订单唯一标识",
                            "required_level": "required",
                        }
                    ]
                },
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                conn = duckdb.connect(str(db_path))
                try:
                    conn.execute("INSERT INTO meta.meta_field_dictionary VALUES ('legacy', 'ID', 'id', '旧字段', '旧说明', 'required', false, 'legacy', 'stg_legacy', current_timestamp, 'legacy_v1')")
                    conn.execute("CREATE TABLE raw.raw_orders (ORDER_ID VARCHAR, NEW_COL VARCHAR, _loaded_at TIMESTAMP)")
                finally:
                    conn.close()

                stdout = StringIO()
                with mock.patch("sys.argv", ["metadata_cli.py", "validate", "--json"]), redirect_stdout(stdout):
                    exit_code = metadata_cli.main()

            result = json.loads(stdout.getvalue())
            self.assertEqual(exit_code, 1)
            self.assertFalse(result["passed"])
            self.assertIsNone(result["refresh"]["field_dictionary"])
            self.assertEqual(result["refresh"]["missing_fields"]["row_count"], 1)

            conn = duckdb.connect(str(db_path))
            try:
                rows = conn.execute("SELECT domain, metadata_version FROM meta.meta_field_dictionary").fetchall()
                missing_rows = conn.execute(
                    "SELECT domain, column_name, severity FROM meta.meta_missing_fields"
                ).fetchall()
            finally:
                conn.close()

            self.assertEqual(rows, [("legacy", "legacy_v1")])
            self.assertEqual(missing_rows, [("orders", "NEW_COL", "blocking")])

    def test_doctor_outputs_text_summary(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir = temp_path / "conf"
            conf_dir.mkdir()
            db_path = temp_path / "warehouse.duckdb"

            _write_yaml(
                conf_dir / "runtime.yaml",
                {
                    "app": {"name": "offline-data-platform", "env": "test", "timezone": "Asia/Shanghai"},
                    "paths": {
                        "duckdb_file": str(db_path),
                        "log_dir": str(temp_path / "logs"),
                        "export_dir": str(temp_path / "exports"),
                    },
                    "pipeline": {
                        "default_job": "test",
                        "stop_on_dbt_test_fail": True,
                        "stop_on_quality_fail": False,
                    },
                    "schema_sync": {"on_type_change": "promote"},
                },
            )
            _write_yaml(
                conf_dir / "sources.yaml",
                {
                    "sources": [
                        {
                            "name": "orders",
                            "enabled": True,
                            "source_type": "db2",
                            "source_table": "ORDERS",
                            "raw_table": "raw_orders",
                            "load_mode": "full_refresh",
                            "primary_key": "ORDER_ID",
                        }
                    ]
                },
            )
            _write_yaml(conf_dir / "export.yaml", {"exports": []})
            _write_yaml(
                conf_dir / "quality_rules.yaml",
                {"quality_rules": {"row_count_checks": [], "metric_checks": [], "reconciliation_checks": []}},
            )
            _write_yaml(
                conf_dir / "domain_registry.yaml",
                {
                    "domains": [
                        {
                            "domain": "orders",
                            "source_name": "orders",
                            "stg_model": "stg_orders",
                            "mart_models": ["mart_contract_tracking"],
                            "is_core": True,
                        }
                    ]
                },
            )
            _write_yaml(
                conf_dir / "field_dictionary.yaml",
                {
                    "fields": [
                        {
                            "domain": "orders",
                            "raw_name": "ORDER_ID",
                            "canonical_name": "order_id",
                            "zh_name": "订单号",
                            "description": "订单唯一标识",
                            "required_level": "required",
                        }
                    ]
                },
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                stdout = StringIO()
                with mock.patch("sys.argv", ["metadata_cli.py", "doctor"]), redirect_stdout(stdout):
                    exit_code = metadata_cli.main()

            output = stdout.getvalue()
            self.assertEqual(exit_code, 0)
            self.assertIn("Metadata Doctor", output)
            self.assertIn("覆盖率摘要", output)
            self.assertIn("优先处理对象", output)
            generated_dir = temp_path / "generated" / "metadata"
            self.assertTrue((generated_dir / "doctor_latest.json").is_file())
            self.assertTrue((generated_dir / "doctor_latest.txt").is_file())

    def test_validate_retries_duckdb_lock_refresh_once(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            project_context = {"generated_metadata_dir": str(temp_path / "generated" / "metadata")}
            validation_result = {
                "passed": True,
                "blocking_errors": [],
                "warnings": [],
                "suggestions": [],
                "coverage_summary": {"overall": {"core": {}, "non_core": {}}, "domains": []},
                "missing_fields": [],
            }
            refresh_result = {
                "field_dictionary": {"row_count": 1, "metadata_version": "v1", "loaded_at": "2026-03-20 00:00:00"},
                "coverage_summary": {"row_count": 1, "metadata_version": "v1", "loaded_at": "2026-03-20 00:00:00"},
                "missing_fields": {"row_count": 0, "metadata_version": "v1", "detected_at": "2026-03-20 00:00:00"},
            }
            stdout = StringIO()

            with mock.patch("ops.metadata_cli.load_project_context", return_value=project_context):
                with mock.patch("ops.metadata_cli.validate", return_value=validation_result):
                    with mock.patch(
                        "ops.metadata_cli._refresh_runtime_tables",
                        side_effect=[Exception("Could not set lock on file"), refresh_result],
                    ) as mocked_refresh:
                        with mock.patch("ops.metadata_cli.time.sleep") as mocked_sleep:
                            with mock.patch("sys.argv", ["metadata_cli.py", "validate", "--json"]), redirect_stdout(stdout):
                                exit_code = metadata_cli.main()

            result = json.loads(stdout.getvalue())
            self.assertEqual(exit_code, 0)
            self.assertTrue(result["passed"])
            self.assertEqual(mocked_refresh.call_count, 2)
            mocked_sleep.assert_called_once()
            self.assertEqual(result["refresh"]["field_dictionary"]["row_count"], 1)

    def test_scaffold_source_writes_expected_files_without_touching_existing_stg(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            (temp_path / "dbt_project" / "models" / "staging").mkdir(parents=True)
            existing_stg = temp_path / "dbt_project" / "models" / "staging" / "stg_orders.sql"
            existing_stg.write_text("-- existing\n", encoding="utf-8")

            stdout = StringIO()
            with mock.patch("ops.metadata_cli.get_project_root", return_value=str(temp_path)):
                with mock.patch(
                    "sys.argv",
                    [
                        "metadata_cli.py",
                        "scaffold-source",
                        "--source",
                        "orders",
                        "--domain",
                        "orders",
                        "--raw-table",
                        "raw_db2_orders",
                    ],
                ), redirect_stdout(stdout):
                    exit_code = metadata_cli.main()

            result = json.loads(stdout.getvalue())
            scaffold_dir = temp_path / "scaffolds" / "orders"
            self.assertEqual(exit_code, 0)
            self.assertTrue((scaffold_dir / "sources.yaml.snippet").is_file())
            self.assertTrue((scaffold_dir / "field_dictionary.yaml.template").is_file())
            self.assertTrue((scaffold_dir / "stg_orders.sql").is_file())
            self.assertTrue(any("已存在" in item for item in result["warnings"]))
            self.assertEqual(existing_stg.read_text(encoding="utf-8"), "-- existing\n")

    def test_sync_dbt_docs_command_outputs_json_and_writes_cache(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            project_context = {"generated_metadata_dir": str(temp_path / "generated" / "metadata")}
            mocked_result = {
                "passed": True,
                "updated_files": ["a.yml"],
                "updated_columns": [{"model": "stg_orders", "column": "order_id"}],
                "updated_count": 1,
                "skipped_columns": [],
                "warnings": [],
            }

            stdout = StringIO()
            with mock.patch("ops.metadata_cli.load_project_context", return_value=project_context):
                with mock.patch("ops.metadata_cli.sync_dbt_docs", return_value=mocked_result):
                    with mock.patch("sys.argv", ["metadata_cli.py", "sync-dbt-docs", "--json"]), redirect_stdout(stdout):
                        exit_code = metadata_cli.main()

            result = json.loads(stdout.getvalue())
            self.assertEqual(exit_code, 0)
            self.assertTrue(result["passed"])
            generated_dir = temp_path / "generated" / "metadata"
            self.assertTrue((generated_dir / "sync_dbt_docs_latest.json").is_file())
            self.assertTrue((generated_dir / "sync_dbt_docs_latest.txt").is_file())


if __name__ == "__main__":
    unittest.main()
