import tempfile
import unittest
from pathlib import Path

import duckdb
import pandas as pd
import yaml

from ops.metadata_p3 import export_metadata_assets, refresh_analysis_views, sync_dbt_docs


def _write_yaml(path: Path, payload: dict):
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


class MetadataP3Tests(unittest.TestCase):
    def _build_project_context(self, temp_path: Path) -> dict:
        project_root = temp_path / "project"
        (project_root / "dbt_project" / "models" / "staging").mkdir(parents=True)
        db_path = temp_path / "warehouse.duckdb"

        fields = [
            {
                "domain": "orders",
                "raw_name": "ORDER_ID",
                "canonical_name": "order_id",
                "zh_name": "订单号",
                "description": "订单唯一标识",
                "required_level": "required",
                "source_name": "orders",
                "stg_model": "stg_orders",
                "mart_models": ["mart_contract_tracking"],
                "is_core": True,
                "raw_table": "raw_orders",
            },
            {
                "domain": "orders",
                "raw_name": "AMOUNT",
                "canonical_name": "amount",
                "zh_name": "订单金额",
                "description": "订单金额",
                "required_level": "required",
                "source_name": "orders",
                "stg_model": "stg_orders",
                "mart_models": ["mart_contract_tracking"],
                "is_core": True,
                "raw_table": "raw_orders",
            },
            {
                "domain": "orders",
                "raw_name": "STATUS",
                "canonical_name": "status",
                "zh_name": "原始订单状态",
                "description": "原始订单状态",
                "required_level": "required",
                "source_name": "orders",
                "stg_model": "stg_orders",
                "mart_models": ["mart_contract_tracking"],
                "is_core": True,
                "raw_table": "raw_orders",
            },
        ]

        domains = [
            {
                "domain": "orders",
                "source_name": "orders",
                "stg_model": "stg_orders",
                "mart_models": ["mart_contract_tracking"],
                "is_core": True,
                "raw_table": "raw_orders",
                "source_type": "db2",
                "source_enabled": True,
            }
        ]

        return {
            "project_root": str(project_root),
            "generated_dir": str(temp_path / "generated"),
            "generated_metadata_dir": str(temp_path / "generated" / "metadata"),
            "runtime_config": {
                "paths": {
                    "duckdb_file": str(db_path),
                    "log_dir": str(temp_path / "logs"),
                    "export_dir": str(temp_path / "exports"),
                }
            },
            "sources_config": {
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
            "export_config": {"exports": []},
            "quality_rules_config": {"quality_rules": {"row_count_checks": [], "metric_checks": [], "reconciliation_checks": []}},
            "registry": {"domains": domains},
            "field_dictionary": {"fields": fields},
            "db2_config": {},
            "dbt_models": [
                {"name": "stg_orders", "path": str(project_root / "dbt_project" / "models" / "staging" / "stg_orders.sql")},
                {"name": "mart_contract_tracking", "path": str(project_root / "dbt_project" / "models" / "marts" / "mart_contract_tracking.sql")},
            ],
            "dbt_model_names": ["mart_contract_tracking", "stg_orders"],
            "dbt_model_name_set": {"mart_contract_tracking", "stg_orders"},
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
            ],
            "source_map": {
                "orders": {
                    "name": "orders",
                    "enabled": True,
                    "source_type": "db2",
                    "source_table": "ORDERS",
                    "raw_table": "raw_orders",
                    "load_mode": "full_refresh",
                    "primary_key": "ORDER_ID",
                }
            },
            "domains": domains,
            "domain_map": {"orders": domains[0]},
            "model_domain_map": {
                "stg_orders": ["orders"],
                "mart_contract_tracking": ["orders"],
            },
            "fields": fields,
        }

    def test_sync_dbt_docs_only_fills_empty_descriptions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            project_context = self._build_project_context(temp_path)
            staging_yml = Path(project_context["project_root"]) / "dbt_project" / "models" / "staging" / "_staging.yml"
            _write_yaml(
                staging_yml,
                {
                    "version": 2,
                    "models": [
                        {
                            "name": "stg_orders",
                            "description": "订单标准化",
                            "columns": [
                                {"name": "order_id"},
                                {"name": "amount"},
                                {"name": "status", "description": "已有说明"},
                            ],
                        }
                    ],
                },
            )

            result = sync_dbt_docs(project_context)
            payload = yaml.safe_load(staging_yml.read_text(encoding="utf-8"))
            columns = {item["name"]: item for item in payload["models"][0]["columns"]}

            self.assertTrue(result["passed"])
            self.assertEqual(result["updated_count"], 2)
            self.assertEqual(columns["order_id"]["description"], "订单号(order_id)：订单唯一标识")
            self.assertEqual(columns["amount"]["description"], "订单金额(amount)：订单金额")
            self.assertEqual(columns["status"]["description"], "已有说明")

    def test_sync_dbt_docs_prefers_owner_domain_when_same_zh_name_conflicts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            project_context = self._build_project_context(temp_path)
            (Path(project_context["project_root"]) / "dbt_project" / "models" / "intermediate").mkdir(parents=True)
            project_context["fields"] = list(project_context["fields"]) + [
                {
                    "domain": "process",
                    "raw_name": "ORDER_ID",
                    "canonical_name": "order_id",
                    "zh_name": "订单号",
                    "description": "所属订单编号",
                    "required_level": "required",
                    "source_name": "process",
                    "stg_model": "stg_process",
                    "mart_models": [],
                    "is_core": False,
                    "raw_table": "raw_process",
                },
                {
                    "domain": "process",
                    "raw_name": "PROCESS_ID",
                    "canonical_name": "process_id",
                    "zh_name": "工序编号",
                    "description": "工序唯一标识",
                    "required_level": "required",
                    "source_name": "process",
                    "stg_model": "stg_process",
                    "mart_models": [],
                    "is_core": False,
                    "raw_table": "raw_process",
                },
            ]
            project_context["model_domain_map"] = {
                "stg_orders": ["orders"],
                "stg_process": ["process"],
                "int_contract_process": ["orders", "process"],
                "mart_contract_tracking": ["orders"],
            }
            intermediate_yml = Path(project_context["project_root"]) / "dbt_project" / "models" / "intermediate" / "_intermediate.yml"
            _write_yaml(
                intermediate_yml,
                {
                    "version": 2,
                    "models": [
                        {
                            "name": "int_contract_process",
                            "columns": [
                                {"name": "order_id"},
                                {"name": "process_id"},
                            ],
                        }
                    ],
                },
            )

            result = sync_dbt_docs(project_context)
            payload = yaml.safe_load(intermediate_yml.read_text(encoding="utf-8"))
            columns = {item["name"]: item for item in payload["models"][0]["columns"]}

            self.assertTrue(result["passed"])
            self.assertEqual(columns["order_id"]["description"], "订单号(order_id)：订单唯一标识")
            self.assertEqual(columns["process_id"]["description"], "工序编号(process_id)：工序唯一标识")
            self.assertEqual(result["warnings"], [])

    def test_refresh_analysis_views_generates_core_mart_sql(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            project_context = self._build_project_context(temp_path)
            db_path = project_context["runtime_config"]["paths"]["duckdb_file"]
            conn = duckdb.connect(db_path)
            try:
                conn.execute("CREATE SCHEMA marts")
                conn.execute("CREATE TABLE marts.mart_contract_tracking AS SELECT 'ORD-1' AS order_id, 10.5 AS amount")
            finally:
                conn.close()

            result = refresh_analysis_views(project_context, skip_dbt_build=True)
            sql_path = Path(project_context["project_root"]) / "dbt_project" / "models" / "analysis_zh" / "analysis_zh_contract_tracking.sql"

            self.assertTrue(result["passed"])
            self.assertTrue(sql_path.is_file())
            content = sql_path.read_text(encoding="utf-8")
            self.assertIn('"订单号(order_id)"', content)
            self.assertIn('"订单金额(amount)"', content)
            self.assertEqual(len(result["generated_models"]), 1)

    def test_export_metadata_assets_writes_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            project_context = self._build_project_context(temp_path)

            result = export_metadata_assets(project_context, core_only=True)
            output_dir = Path(result["output_dir"])
            field_csv = output_dir / "field_dictionary.csv"
            workbook = output_dir / "metadata_assets.xlsx"
            handbook = output_dir / "core_domain_handbooks" / "orders.xlsx"
            manifest = output_dir / "delivery_manifest.xlsx"
            readme = output_dir / "delivery_readme.txt"

            self.assertTrue(result["passed"])
            self.assertTrue(field_csv.is_file())
            self.assertTrue(workbook.is_file())
            self.assertTrue(handbook.is_file())
            self.assertTrue(manifest.is_file())
            self.assertTrue(readme.is_file())
            self.assertGreaterEqual(result["template_file_count"], 3)

            df = pd.read_csv(field_csv)
            self.assertIn("bilingual_name", df.columns)
            self.assertEqual(df.iloc[0]["bilingual_name"], "订单号(order_id)")

            with pd.ExcelFile(workbook) as workbook_file:
                workbook_sheets = set(workbook_file.sheet_names)
            self.assertIn("delivery_index", workbook_sheets)
            self.assertIn("usage_notes", workbook_sheets)
            self.assertIn("priority_items", workbook_sheets)

            with pd.ExcelFile(handbook) as handbook_file:
                handbook_sheets = set(handbook_file.sheet_names)
            self.assertIn("overview", handbook_sheets)
            self.assertIn("field_dictionary", handbook_sheets)

            readme_text = readme.read_text(encoding="utf-8")
            self.assertIn("建议阅读顺序", readme_text)
            self.assertIn("metadata_assets.xlsx", readme_text)


if __name__ == "__main__":
    unittest.main()
