import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb
import yaml

from ops.metadata_loader import load_metadata
from ops.metadata_validator import refresh_metadata, validate
from storage.init_db import init_db


def _write_yaml(path: Path, payload: dict):
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


class MetadataValidatorTests(unittest.TestCase):
    def _prepare_conf_dir(
        self,
        temp_path: Path,
        domains: list,
        fields: list,
        sources: list | None = None,
        exports: list | None = None,
        quality_rules: dict | None = None,
    ) -> tuple[Path, Path]:
        conf_dir = temp_path / "conf"
        conf_dir.mkdir()
        db_path = temp_path / "warehouse.duckdb"

        if sources is None:
            generated_sources = []
            seen_source_names = set()
            for item in domains:
                source_name = item["source_name"]
                if source_name in seen_source_names:
                    continue
                seen_source_names.add(source_name)
                generated_sources.append(
                    {
                        "name": source_name,
                        "enabled": True,
                        "source_type": "db2",
                        "source_table": source_name.upper(),
                        "raw_table": f"raw_{source_name}",
                        "load_mode": "full_refresh",
                        "primary_key": "ID",
                    }
                )
            sources = generated_sources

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
        _write_yaml(conf_dir / "sources.yaml", {"sources": sources or []})
        _write_yaml(conf_dir / "export.yaml", {"exports": exports or []})
        _write_yaml(
            conf_dir / "quality_rules.yaml",
            quality_rules or {"quality_rules": {"row_count_checks": [], "metric_checks": [], "reconciliation_checks": []}},
        )
        _write_yaml(conf_dir / "domain_registry.yaml", {"domains": domains})
        _write_yaml(conf_dir / "field_dictionary.yaml", {"fields": fields})
        return conf_dir, db_path

    def test_load_metadata_enriches_fields_with_domain_context(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, _ = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": ["mart_contract_tracking"],
                        "is_core": True,
                    }
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "order_id",
                        "zh_name": "订单号",
                        "description": "订单唯一标识",
                        "required_level": "required",
                    }
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                metadata = load_metadata()

            self.assertEqual(metadata["fields"][0]["source_name"], "orders")
            self.assertEqual(metadata["fields"][0]["stg_model"], "stg_orders")
            self.assertTrue(metadata["fields"][0]["is_core"])
            self.assertEqual(metadata["fields"][0]["raw_table"], "raw_orders")

    def test_validate_reports_blocking_errors_and_warnings(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, _ = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": ["mart_contract_tracking"],
                        "is_core": True,
                    },
                    {
                        "domain": "materials",
                        "source_name": "materials",
                        "stg_model": "stg_materials",
                        "mart_models": [],
                        "is_core": False,
                    },
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "order_id",
                        "zh_name": "",
                        "description": "订单唯一标识",
                        "required_level": "required",
                    },
                    {
                        "domain": "materials",
                        "raw_name": "MATERIAL_ID",
                        "canonical_name": "material_id",
                        "zh_name": "",
                        "description": "",
                        "required_level": "optional",
                    },
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                result = validate(load_metadata())

            self.assertFalse(result["passed"])
            self.assertTrue(any("缺少 zh_name" in item for item in result["blocking_errors"]))
            self.assertTrue(any("缺少 zh_name" in item for item in result["warnings"]))
            self.assertTrue(any("缺少 description" in item for item in result["warnings"]))

    def test_validate_checks_domain_uniqueness_and_required_level(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, _ = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": [],
                        "is_core": True,
                    }
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "dup_name",
                        "zh_name": "订单号",
                        "description": "订单唯一标识",
                        "required_level": "required",
                    },
                    {
                        "domain": "orders",
                        "raw_name": "CUSTOMER_ID",
                        "canonical_name": "dup_name",
                        "zh_name": "客户编号",
                        "description": "客户主数据编号",
                        "required_level": "maybe",
                    },
                    {
                        "domain": "unknown",
                        "raw_name": "X",
                        "canonical_name": "x",
                        "zh_name": "未知",
                        "description": "未知字段",
                        "required_level": "required",
                    },
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                result = validate(load_metadata())

            self.assertFalse(result["passed"])
            self.assertTrue(any("重复" in item for item in result["blocking_errors"]))
            self.assertTrue(any("required_level" in item for item in result["blocking_errors"]))
            self.assertTrue(any("未在 domain_registry.yaml 注册" in item for item in result["blocking_errors"]))

    def test_validate_blocks_duplicate_zh_name_within_same_domain(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, _ = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": [],
                        "is_core": True,
                    }
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_STATUS",
                        "canonical_name": "order_status",
                        "zh_name": "订单状态",
                        "description": "汇总状态",
                        "required_level": "required",
                    },
                    {
                        "domain": "orders",
                        "raw_name": "RAW_STATUS",
                        "canonical_name": "raw_status",
                        "zh_name": "订单状态",
                        "description": "原始状态",
                        "required_level": "required",
                    },
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                result = validate(load_metadata())

            self.assertFalse(result["passed"])
            self.assertTrue(any("zh_name" in item and "重复" in item for item in result["blocking_errors"]))

    def test_validate_returns_coverage_summary(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, _ = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": ["mart_contract_tracking"],
                        "is_core": True,
                    },
                    {
                        "domain": "materials",
                        "source_name": "materials",
                        "stg_model": "stg_materials",
                        "mart_models": [],
                        "is_core": False,
                    },
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "order_id",
                        "zh_name": "订单号",
                        "description": "订单唯一标识",
                        "required_level": "required",
                    },
                    {
                        "domain": "orders",
                        "raw_name": "AMOUNT",
                        "canonical_name": "amount",
                        "zh_name": "订单金额",
                        "description": "",
                        "required_level": "required",
                    },
                    {
                        "domain": "materials",
                        "raw_name": "MATERIAL_ID",
                        "canonical_name": "material_id",
                        "zh_name": "",
                        "description": "物料唯一标识",
                        "required_level": "required",
                    },
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                result = validate(load_metadata())

            overall = result["coverage_summary"]["overall"]
            domain_rows = {item["domain"]: item for item in result["coverage_summary"]["domains"]}
            self.assertEqual(domain_rows["orders"]["field_total"], 2)
            self.assertEqual(domain_rows["orders"]["full_coverage_count"], 1)
            self.assertEqual(domain_rows["orders"]["full_coverage_pct"], 50.0)
            self.assertEqual(overall["core"]["full_coverage_pct"], 50.0)
            self.assertEqual(overall["non_core"]["full_coverage_pct"], 0.0)

    def test_validate_blocks_orphan_source_and_invalid_registered_models(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, _ = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_not_exists",
                        "mart_models": ["mart_missing"],
                        "is_core": False,
                    }
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "order_id",
                        "zh_name": "订单号",
                        "description": "订单唯一标识",
                        "required_level": "required",
                    }
                ],
                sources=[
                    {
                        "name": "orphan_source",
                        "enabled": True,
                        "source_type": "db2",
                        "source_table": "ORPHAN",
                        "raw_table": "raw_orphan",
                        "load_mode": "full_refresh",
                        "primary_key": "ID",
                    }
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                result = validate(load_metadata())

            self.assertFalse(result["passed"])
            self.assertTrue(any("未在 sources.yaml 中定义" in item for item in result["blocking_errors"]))
            self.assertTrue(any("未在 domain_registry.yaml 注册" in item for item in result["blocking_errors"]))
            self.assertTrue(any("stg_model 'stg_not_exists'" in item for item in result["blocking_errors"]))
            self.assertTrue(any("mart_model 'mart_missing'" in item for item in result["blocking_errors"]))

    def test_validate_detects_missing_raw_fields_with_core_blocking_and_non_core_warning(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, db_path = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": ["mart_contract_tracking"],
                        "is_core": True,
                    },
                    {
                        "domain": "materials",
                        "source_name": "materials",
                        "stg_model": "stg_materials",
                        "mart_models": [],
                        "is_core": False,
                    },
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "order_id",
                        "zh_name": "订单号",
                        "description": "订单唯一标识",
                        "required_level": "required",
                    },
                    {
                        "domain": "materials",
                        "raw_name": "MATERIAL_ID",
                        "canonical_name": "material_id",
                        "zh_name": "物料编号",
                        "description": "物料唯一标识",
                        "required_level": "required",
                    },
                ],
                sources=[
                    {
                        "name": "orders",
                        "enabled": True,
                        "source_type": "csv",
                        "file_path": str(temp_path / "orders.csv"),
                        "raw_table": "raw_orders",
                        "load_mode": "full_refresh",
                        "primary_key": "ORDER_ID",
                    },
                    {
                        "name": "materials",
                        "enabled": True,
                        "source_type": "csv",
                        "file_path": str(temp_path / "materials.csv"),
                        "raw_table": "raw_materials",
                        "load_mode": "full_refresh",
                        "primary_key": "MATERIAL_ID",
                    },
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                conn = duckdb.connect(str(db_path))
                try:
                    conn.execute("CREATE TABLE raw.raw_orders (ORDER_ID VARCHAR, NEW_COL VARCHAR, _loaded_at TIMESTAMP)")
                    conn.execute("CREATE TABLE raw.raw_materials (MATERIAL_ID VARCHAR, EXTRA_COL VARCHAR, _loaded_at TIMESTAMP)")
                finally:
                    conn.close()
                result = validate(load_metadata())

            self.assertFalse(result["passed"])
            self.assertTrue(any("NEW_COL" in item for item in result["blocking_errors"]))
            self.assertTrue(any("EXTRA_COL" in item for item in result["warnings"]))
            severities = {(item["domain"], item["column_name"]): item["severity"] for item in result["missing_fields"]}
            self.assertEqual(severities[("orders", "NEW_COL")], "blocking")
            self.assertEqual(severities[("materials", "EXTRA_COL")], "warning")
            self.assertEqual(result["priority_items"][0]["domain"], "orders")
            self.assertEqual(result["priority_items"][0]["priority_level"], "P1")
            self.assertEqual(result["priority_items"][1]["domain"], "materials")

    def test_validate_blocks_core_domain_without_complete_dictionary(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, _ = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": ["mart_contract_tracking"],
                        "is_core": True,
                    }
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "order_id",
                        "zh_name": "订单号",
                        "description": "",
                        "required_level": "required",
                    }
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                result = validate(load_metadata())

            self.assertFalse(result["passed"])
            self.assertTrue(any("字段字典未完整覆盖" in item for item in result["blocking_errors"]))

    def test_validate_blocks_core_export_mapping_gap_when_object_exists(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, db_path = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": ["mart_contract_tracking"],
                        "is_core": True,
                    }
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "order_id",
                        "zh_name": "订单号",
                        "description": "订单唯一标识",
                        "required_level": "required",
                    }
                ],
                exports=[
                    {
                        "name": "orders_export",
                        "enabled": True,
                        "source_model": "mart_contract_tracking",
                        "source_schema": "marts",
                        "format": "csv",
                        "header_mode": "zh",
                        "output_path": str(temp_path / "exports" / "csv"),
                        "file_name_pattern": "orders.csv",
                    }
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                conn = duckdb.connect(str(db_path))
                try:
                    conn.execute("CREATE TABLE marts.mart_contract_tracking AS SELECT 'ORD-1' AS order_id, 10 AS amount")
                finally:
                    conn.close()
                result = validate(load_metadata())

            self.assertFalse(result["passed"])
            self.assertTrue(any("amount" in item and "缺少中文映射" in item for item in result["blocking_errors"]))

    def test_refresh_metadata_writes_runtime_snapshot(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir, db_path = self._prepare_conf_dir(
                temp_path,
                [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": ["mart_contract_tracking"],
                        "is_core": True,
                    }
                ],
                [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "order_id",
                        "zh_name": "订单号",
                        "description": "订单唯一标识",
                        "required_level": "required",
                    }
                ],
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                init_db()
                metadata = load_metadata()
                result = validate(metadata)
                self.assertTrue(result["passed"])
                refresh_result = refresh_metadata(metadata)

            conn = duckdb.connect(str(db_path))
            try:
                rows = conn.execute(
                    """
                    SELECT domain, canonical_name, zh_name, source_name, stg_model, metadata_version
                    FROM meta.meta_field_dictionary
                    """
                ).fetchall()
            finally:
                conn.close()

            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][0], "orders")
            self.assertEqual(rows[0][1], "order_id")
            self.assertEqual(rows[0][2], "订单号")
            self.assertEqual(rows[0][3], "orders")
            self.assertEqual(rows[0][4], "stg_orders")
            self.assertEqual(rows[0][5], refresh_result["metadata_version"])


if __name__ == "__main__":
    unittest.main()
