import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb
import pandas as pd
import yaml

from ingestion.jobs.run_all_sources import run_all_sources
from ops.run_export import run_export
from storage.init_db import init_db


def _write_yaml(path: Path, payload: dict):
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


class OpsIntegrationTests(unittest.TestCase):
    def _prepare_conf_dir(self, temp_path: Path) -> tuple[Path, Path, Path]:
        conf_dir = temp_path / "conf"
        conf_dir.mkdir()

        db_path = temp_path / "warehouse.duckdb"
        logs_path = temp_path / "logs"
        exports_path = temp_path / "exports"

        _write_yaml(
            conf_dir / "runtime.yaml",
            {
                "app": {"name": "offline-data-platform", "env": "test", "timezone": "Asia/Shanghai"},
                "paths": {
                    "duckdb_file": str(db_path),
                    "log_dir": str(logs_path),
                    "export_dir": str(exports_path),
                },
                "pipeline": {
                    "default_job": "test",
                    "stop_on_dbt_test_fail": True,
                    "stop_on_quality_fail": False,
                },
                "schema_sync": {"on_type_change": "promote"},
            },
        )
        _write_yaml(conf_dir / "quality_rules.yaml", {"quality_rules": {"row_count_checks": [], "metric_checks": []}})
        _write_yaml(conf_dir / "domain_registry.yaml", {"domains": []})
        _write_yaml(conf_dir / "field_dictionary.yaml", {"fields": []})
        return conf_dir, db_path, exports_path

    def test_run_all_sources_continues_when_one_source_fails(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, db_path, _ = self._prepare_conf_dir(temp_path)

            good_csv = temp_path / "good.csv"
            good_csv.write_text("ID,NAME\n1,Alice\n2,Bob\n", encoding="utf-8")

            _write_yaml(
                conf_dir / "sources.yaml",
                {
                    "sources": [
                        {
                            "name": "good_csv",
                            "enabled": True,
                            "source_type": "csv",
                            "file_path": str(good_csv),
                            "raw_table": "raw_good_csv",
                            "load_mode": "full_refresh",
                            "primary_key": "ID",
                        },
                        {
                            "name": "bad_csv",
                            "enabled": True,
                            "source_type": "csv",
                            "file_path": str(temp_path / "missing.csv"),
                            "raw_table": "raw_bad_csv",
                            "load_mode": "full_refresh",
                            "primary_key": "ID",
                        },
                    ]
                },
            )
            _write_yaml(conf_dir / "export.yaml", {"exports": []})

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                results = run_all_sources(batch_id="it_batch")

            statuses = {item["source"]: item["status"] for item in results}
            self.assertEqual(statuses["good_csv"], "success")
            self.assertEqual(statuses["bad_csv"], "failed")

            conn = duckdb.connect(str(db_path))
            try:
                log_rows = conn.execute(
                    "SELECT source_name, status FROM ops.ops_ingestion_log ORDER BY source_name"
                ).fetchall()
            finally:
                conn.close()
            self.assertEqual(log_rows, [("bad_csv", "failed"), ("good_csv", "success")])

    def test_upsert_mode_updates_existing_rows(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, db_path, _ = self._prepare_conf_dir(temp_path)

            data_file = temp_path / "upsert.csv"
            data_file.write_text("ID,VALUE\n1,A\n2,B\n", encoding="utf-8")

            _write_yaml(
                conf_dir / "sources.yaml",
                {
                    "sources": [
                        {
                            "name": "upsert_csv",
                            "enabled": True,
                            "source_type": "csv",
                            "file_path": str(data_file),
                            "raw_table": "raw_upsert_csv",
                            "load_mode": "upsert",
                            "primary_key": "ID",
                        }
                    ]
                },
            )
            _write_yaml(conf_dir / "export.yaml", {"exports": []})

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                run_all_sources(batch_id="upsert_1")

                data_file.write_text("ID,VALUE\n2,B2\n3,C\n", encoding="utf-8")
                run_all_sources(batch_id="upsert_2")

            conn = duckdb.connect(str(db_path))
            try:
                rows = conn.execute(
                    'SELECT "ID", "VALUE" FROM raw.raw_upsert_csv ORDER BY "ID"'
                ).fetchall()
            finally:
                conn.close()

            self.assertEqual(rows, [(1, "A"), (2, "B2"), (3, "C")])

    def test_run_export_marks_missing_model_as_failed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, db_path, exports_path = self._prepare_conf_dir(temp_path)

            _write_yaml(conf_dir / "sources.yaml", {"sources": []})
            _write_yaml(
                conf_dir / "export.yaml",
                {
                    "exports": [
                        {
                            "name": "good_export",
                            "enabled": True,
                            "source_model": "demo_export",
                            "source_schema": "marts",
                            "format": "csv",
                            "output_path": str(exports_path / "csv"),
                            "file_name_pattern": "demo_export.csv",
                        },
                        {
                            "name": "bad_export",
                            "enabled": True,
                            "source_model": "missing_export",
                            "source_schema": "marts",
                            "format": "csv",
                            "output_path": str(exports_path / "csv"),
                            "file_name_pattern": "missing_export.csv",
                        },
                    ]
                },
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                conn = duckdb.connect(str(db_path))
                try:
                    conn.execute("CREATE TABLE marts.demo_export AS SELECT 1 AS id")
                finally:
                    conn.close()

                result = run_export("export_it")

            self.assertFalse(result["passed"])
            self.assertEqual(result["fail_count"], 1)
            statuses = {item["name"]: item["status"] for item in result["results"]}
            self.assertEqual(statuses["good_export"], "success")
            self.assertEqual(statuses["bad_export"], "failed")
            self.assertEqual(len(result["archived"]), 1)

    def test_run_export_supports_zh_and_en_zh_headers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, db_path, exports_path = self._prepare_conf_dir(temp_path)

            _write_yaml(conf_dir / "sources.yaml", {"sources": []})
            _write_yaml(
                conf_dir / "export.yaml",
                {
                    "exports": [
                        {
                            "name": "zh_export",
                            "enabled": True,
                            "source_model": "demo_export_zh",
                            "source_schema": "marts",
                            "format": "csv",
                            "header_mode": "zh",
                            "output_path": str(exports_path / "csv"),
                            "file_name_pattern": "demo_export_zh.csv",
                        },
                        {
                            "name": "en_zh_export",
                            "enabled": True,
                            "source_model": "demo_export_en_zh",
                            "source_schema": "marts",
                            "format": "csv",
                            "header_mode": "en_zh",
                            "output_path": str(exports_path / "csv"),
                            "file_name_pattern": "demo_export_en_zh.csv",
                        },
                    ]
                },
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                conn = duckdb.connect(str(db_path))
                try:
                    conn.execute("DELETE FROM meta.meta_field_dictionary")
                    conn.execute(
                        """
                        INSERT INTO meta.meta_field_dictionary (
                            domain, raw_name, canonical_name, zh_name, description,
                            required_level, is_core, source_name, stg_model, loaded_at, metadata_version
                        ) VALUES
                            ('orders', 'ORDER_ID', 'order_id', '订单号', '订单唯一标识', 'required', true, 'orders', 'stg_orders', current_timestamp, 'v1'),
                            ('orders', 'AMOUNT', 'amount', '订单金额', '订单金额', 'required', true, 'orders', 'stg_orders', current_timestamp, 'v1')
                        """
                    )
                    conn.execute("CREATE TABLE marts.demo_export_zh AS SELECT 'ORD-1' AS order_id, 10.5 AS amount")
                    conn.execute("CREATE TABLE marts.demo_export_en_zh AS SELECT 'ORD-2' AS order_id, 20.0 AS amount")
                finally:
                    conn.close()

                result = run_export("export_header_it")

            self.assertTrue(result["passed"])
            zh_file = exports_path / "csv" / "demo_export_zh.csv"
            en_zh_file = exports_path / "csv" / "demo_export_en_zh.csv"
            zh_df = pd.read_csv(zh_file)
            en_zh_df = pd.read_csv(en_zh_file)
            self.assertEqual(list(zh_df.columns), ["订单号", "订单金额"])
            self.assertEqual(list(en_zh_df.columns), ["订单号(order_id)", "订单金额(amount)"])

    def test_run_export_keeps_english_header_when_mapping_missing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, db_path, exports_path = self._prepare_conf_dir(temp_path)

            _write_yaml(conf_dir / "sources.yaml", {"sources": []})
            _write_yaml(
                conf_dir / "export.yaml",
                {
                    "exports": [
                        {
                            "name": "partial_mapping_export",
                            "enabled": True,
                            "source_model": "demo_partial_export",
                            "source_schema": "marts",
                            "format": "csv",
                            "header_mode": "zh",
                            "output_path": str(exports_path / "csv"),
                            "file_name_pattern": "demo_partial_export.csv",
                        }
                    ]
                },
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                conn = duckdb.connect(str(db_path))
                try:
                    conn.execute("DELETE FROM meta.meta_field_dictionary")
                    conn.execute(
                        """
                        INSERT INTO meta.meta_field_dictionary (
                            domain, raw_name, canonical_name, zh_name, description,
                            required_level, is_core, source_name, stg_model, loaded_at, metadata_version
                        ) VALUES
                            ('orders', 'ORDER_ID', 'order_id', '订单号', '订单唯一标识', 'required', true, 'orders', 'stg_orders', current_timestamp, 'v1')
                        """
                    )
                    conn.execute("CREATE TABLE marts.demo_partial_export AS SELECT 'ORD-1' AS order_id, 10.5 AS amount")
                finally:
                    conn.close()

                result = run_export("export_partial_header_it")

            self.assertTrue(result["passed"])
            file_path = exports_path / "csv" / "demo_partial_export.csv"
            exported_df = pd.read_csv(file_path)
            self.assertEqual(list(exported_df.columns), ["订单号", "amount"])
            warnings = result["results"][0]["warnings"]
            self.assertTrue(any("amount" in item for item in warnings))


if __name__ == "__main__":
    unittest.main()
