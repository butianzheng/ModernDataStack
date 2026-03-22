import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from ops.metadata_loader import load_project_context


def _write_yaml(path: Path, payload: dict):
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


class MetadataLoaderTests(unittest.TestCase):
    def test_load_project_context_aggregates_runtime_export_quality_and_dbt_models(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir = temp_path / "conf"
            conf_dir.mkdir()

            _write_yaml(
                conf_dir / "runtime.yaml",
                {
                    "paths": {
                        "duckdb_file": str(temp_path / "warehouse.duckdb"),
                        "log_dir": str(temp_path / "logs"),
                        "export_dir": str(temp_path / "exports"),
                    }
                },
            )
            _write_yaml(
                conf_dir / "sources.yaml",
                {
                    "sources": [
                        {
                            "name": "orders",
                            "source_type": "db2",
                            "source_table": "ORDERS",
                            "raw_table": "raw_orders",
                            "load_mode": "full_refresh",
                        }
                    ]
                },
            )
            _write_yaml(
                conf_dir / "export.yaml",
                {
                    "exports": [
                        {
                            "name": "orders_export",
                            "source_model": "mart_contract_tracking",
                            "format": "csv",
                            "output_path": "exports/csv",
                            "file_name_pattern": "orders.csv",
                        }
                    ]
                },
            )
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
                context = load_project_context()

            self.assertEqual(context["runtime_config"]["app"]["timezone"], "Asia/Shanghai")
            self.assertEqual(context["export_config"]["exports"][0]["header_mode"], "en")
            self.assertIn("mart_contract_tracking", context["dbt_model_name_set"])
            self.assertEqual(context["fields"][0]["source_name"], "orders")
            self.assertTrue(context["generated_dir"].endswith("/generated"))
            self.assertTrue(context["generated_metadata_dir"].endswith("/generated/metadata"))

    def test_load_project_context_infers_intermediate_model_domains_from_refs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            conf_dir = temp_path / "conf"
            conf_dir.mkdir()
            (temp_path / "dbt_project" / "models" / "staging").mkdir(parents=True)
            (temp_path / "dbt_project" / "models" / "intermediate").mkdir(parents=True)

            _write_yaml(
                conf_dir / "runtime.yaml",
                {
                    "paths": {
                        "duckdb_file": str(temp_path / "warehouse.duckdb"),
                        "log_dir": str(temp_path / "logs"),
                        "export_dir": str(temp_path / "exports"),
                    }
                },
            )
            _write_yaml(
                conf_dir / "sources.yaml",
                {
                    "sources": [
                        {
                            "name": "orders",
                            "source_type": "db2",
                            "source_table": "ORDERS",
                            "raw_table": "raw_orders",
                            "load_mode": "full_refresh",
                        },
                        {
                            "name": "process",
                            "source_type": "db2",
                            "source_table": "PROCESS",
                            "raw_table": "raw_process",
                            "load_mode": "full_refresh",
                        },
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
                        },
                        {
                            "domain": "process",
                            "source_name": "process",
                            "stg_model": "stg_process",
                            "mart_models": [],
                            "is_core": False,
                        },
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
                        },
                        {
                            "domain": "process",
                            "raw_name": "PROCESS_ID",
                            "canonical_name": "process_id",
                            "zh_name": "工序编号",
                            "description": "工序唯一标识",
                            "required_level": "required",
                        },
                    ]
                },
            )
            (temp_path / "dbt_project" / "models" / "staging" / "stg_orders.sql").write_text(
                "select ORDER_ID as order_id from {{ source('raw', 'raw_orders') }}\n",
                encoding="utf-8",
            )
            (temp_path / "dbt_project" / "models" / "staging" / "stg_process.sql").write_text(
                "select PROCESS_ID as process_id, ORDER_ID as order_id from {{ source('raw', 'raw_process') }}\n",
                encoding="utf-8",
            )
            (temp_path / "dbt_project" / "models" / "intermediate" / "int_contract_process.sql").write_text(
                "select o.order_id, p.process_id from {{ ref('stg_orders') }} o left join {{ ref('stg_process') }} p on o.order_id = p.order_id\n",
                encoding="utf-8",
            )

            with mock.patch.dict("os.environ", {"OFFLINE_MDS_CONF_DIR": str(conf_dir)}, clear=False):
                with mock.patch("ops.metadata_loader.get_project_root", return_value=str(temp_path)):
                    context = load_project_context()

            self.assertEqual(context["model_domain_map"]["stg_orders"], ["orders"])
            self.assertEqual(context["model_domain_map"]["stg_process"], ["process"])
            self.assertEqual(context["model_domain_map"]["int_contract_process"], ["orders", "process"])


if __name__ == "__main__":
    unittest.main()
