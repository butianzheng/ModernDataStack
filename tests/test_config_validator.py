import unittest

from ops.config_validator import (
    normalize_config,
    validate_domain_registry,
    validate_field_dictionary,
    validate_quality_rules,
    validate_sources,
)


class ConfigValidatorTests(unittest.TestCase):
    def test_upsert_mode_is_allowed_when_primary_key_exists(self):
        config = {
            "sources": [
                {
                    "name": "materials",
                    "source_type": "csv",
                    "file_path": "data/mock_materials.csv",
                    "raw_table": "raw_db2_materials",
                    "load_mode": "upsert",
                    "primary_key": "MATERIAL_ID",
                }
            ]
        }
        self.assertEqual(validate_sources(config), [])

    def test_missing_source_file_is_reported(self):
        config = {
            "sources": [
                {
                    "name": "bad_csv",
                    "source_type": "csv",
                    "file_path": "data/not_exists.csv",
                    "raw_table": "raw_bad_csv",
                    "load_mode": "full_refresh",
                }
            ]
        }
        errors = validate_sources(config)
        self.assertTrue(any("文件不存在" in error for error in errors))

    def test_metric_sql_must_start_with_select(self):
        errors = validate_quality_rules(
            {
                "quality_rules": {
                    "metric_checks": [
                        {"name": "bad_metric", "metric_sql": "DELETE FROM marts.mart_contract_tracking"}
                    ]
                }
            }
        )
        self.assertTrue(any("SELECT" in error for error in errors))

    def test_export_header_mode_must_be_valid(self):
        from ops.config_validator import validate_export

        errors = validate_export(
            {
                "exports": [
                    {
                        "name": "bad_export",
                        "source_model": "mart_contract_tracking",
                        "format": "csv",
                        "header_mode": "bad",
                        "output_path": "exports/csv",
                        "file_name_pattern": "bad.csv",
                    }
                ]
            }
        )
        self.assertTrue(any("header_mode" in error for error in errors))

    def test_domain_registry_requires_valid_fields(self):
        errors = validate_domain_registry(
            {
                "domains": [
                    {
                        "domain": "orders",
                        "source_name": "orders",
                        "stg_model": "stg_orders",
                        "mart_models": "mart_contract_tracking",
                        "is_core": "yes",
                    }
                ]
            }
        )
        self.assertTrue(any("mart_models" in error for error in errors))

    def test_field_dictionary_required_level_must_be_valid(self):
        errors = validate_field_dictionary(
            {
                "fields": [
                    {
                        "domain": "orders",
                        "raw_name": "ORDER_ID",
                        "canonical_name": "order_id",
                        "zh_name": "订单号",
                        "description": "订单唯一标识",
                        "required_level": "must",
                    }
                ]
            }
        )
        self.assertTrue(any("required_level" in error for error in errors))

    def test_normalize_config_applies_export_header_mode_default(self):
        normalized = normalize_config(
            "export",
            {
                "exports": [
                    {
                        "name": "demo",
                        "source_model": "mart_contract_tracking",
                        "format": "csv",
                        "output_path": "exports/csv",
                        "file_name_pattern": "demo.csv",
                    }
                ]
            },
        )
        self.assertEqual(normalized["exports"][0]["header_mode"], "en")


if __name__ == "__main__":
    unittest.main()
