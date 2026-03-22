"""轻量配置 schema 定义与默认值处理"""
from copy import deepcopy


VALID_SOURCE_TYPES = {"db2", "db2_mock", "csv", "excel"}
VALID_LOAD_MODES = {"full_refresh", "timestamp_incremental", "upsert"}
VALID_EXPORT_FORMATS = {"csv", "excel"}
VALID_EXPORT_HEADER_MODES = {"en", "zh", "en_zh"}
VALID_SCHEMA_SYNC_ACTIONS = {"warn", "fail", "promote"}
VALID_REQUIRED_LEVELS = {"required", "optional"}


CONFIG_SCHEMAS = {
    "runtime": {
        "type": "dict",
        "required": True,
        "fields": {
            "app": {
                "type": "dict",
                "default": {},
                "fields": {
                    "name": {"type": "str", "default": "offline-data-platform"},
                    "env": {"type": "str", "default": "dev"},
                    "timezone": {"type": "str", "default": "Asia/Shanghai"},
                },
            },
            "paths": {
                "type": "dict",
                "required": True,
                "fields": {
                    "duckdb_file": {"type": "str", "required": True},
                    "log_dir": {"type": "str", "required": True},
                    "export_dir": {"type": "str", "required": True},
                },
            },
            "pipeline": {
                "type": "dict",
                "default": {},
                "fields": {
                    "default_job": {"type": "str", "default": "daily"},
                    "stop_on_dbt_test_fail": {"type": "bool", "default": True},
                    "stop_on_quality_fail": {"type": "bool", "default": False},
                },
            },
            "schema_sync": {
                "type": "dict",
                "default": {},
                "fields": {
                    "on_type_change": {
                        "type": "str",
                        "default": "promote",
                        "enum": sorted(VALID_SCHEMA_SYNC_ACTIONS),
                    }
                },
            },
        },
    },
    "sources": {
        "type": "dict",
        "required": True,
        "fields": {
            "sources": {
                "type": "list",
                "required": True,
                "items": {
                    "type": "dict",
                    "fields": {
                        "name": {"type": "str", "required": True},
                        "enabled": {"type": "bool", "default": True},
                        "source_type": {
                            "type": "str",
                            "required": True,
                            "enum": sorted(VALID_SOURCE_TYPES),
                        },
                        "source_table": {"type": "str"},
                        "raw_table": {"type": "str", "required": True},
                        "load_mode": {
                            "type": "str",
                            "required": True,
                            "enum": sorted(VALID_LOAD_MODES),
                        },
                        "primary_key": {"type": "str"},
                        "incremental_key": {"type": "str"},
                        "file_path": {"type": "str"},
                        "mock_file": {"type": "str"},
                        "sheet_name": {"types": ["str", "int"]},
                    },
                },
            }
        },
    },
    "export": {
        "type": "dict",
        "required": True,
        "fields": {
            "exports": {
                "type": "list",
                "required": True,
                "items": {
                    "type": "dict",
                    "fields": {
                        "name": {"type": "str", "required": True},
                        "enabled": {"type": "bool", "default": True},
                        "source_model": {"type": "str", "required": True},
                        "source_schema": {"type": "str", "default": "marts"},
                        "format": {
                            "type": "str",
                            "required": True,
                            "enum": sorted(VALID_EXPORT_FORMATS),
                        },
                        "header_mode": {
                            "type": "str",
                            "default": "en",
                            "enum": sorted(VALID_EXPORT_HEADER_MODES),
                        },
                        "output_path": {"type": "str", "required": True},
                        "file_name_pattern": {"type": "str", "required": True},
                    },
                },
            }
        },
    },
    "quality_rules": {
        "type": "dict",
        "required": True,
        "fields": {
            "quality_rules": {
                "type": "dict",
                "default": {},
                "fields": {
                    "row_count_checks": {
                        "type": "list",
                        "default": [],
                        "items": {
                            "type": "dict",
                            "fields": {
                                "target": {"type": "str", "required": True},
                                "schema": {"type": "str", "default": "marts"},
                                "min_rows": {"types": ["int", "float"], "default": 1},
                                "max_deviation_pct": {"types": ["int", "float"], "default": 50},
                                "history_mean_min_samples": {"type": "int", "default": 2},
                                "history_mean_max_deviation_pct": {"types": ["int", "float"], "default": 50},
                            },
                        },
                    },
                    "metric_checks": {
                        "type": "list",
                        "default": [],
                        "items": {
                            "type": "dict",
                            "fields": {
                                "name": {"type": "str", "required": True},
                                "description": {"type": "str", "default": ""},
                                "metric_sql": {"type": "str", "required": True},
                                "max_deviation_pct": {"types": ["int", "float"], "default": 20},
                                "history_mean_min_samples": {"type": "int", "default": 2},
                                "history_mean_max_deviation_pct": {"types": ["int", "float"], "default": 20},
                            },
                        },
                    },
                    "reconciliation_checks": {"type": "list", "default": []},
                },
            }
        },
    },
    "domain_registry": {
        "type": "dict",
        "required": True,
        "fields": {
            "domains": {
                "type": "list",
                "required": True,
                "items": {
                    "type": "dict",
                    "fields": {
                        "domain": {"type": "str", "required": True},
                        "source_name": {"type": "str", "required": True},
                        "stg_model": {"type": "str", "required": True},
                        "mart_models": {"type": "list", "default": [], "items": {"type": "str"}},
                        "is_core": {"type": "bool", "default": False},
                    },
                },
            }
        },
    },
    "field_dictionary": {
        "type": "dict",
        "required": True,
        "fields": {
            "fields": {
                "type": "list",
                "required": True,
                "items": {
                    "type": "dict",
                    "fields": {
                        "domain": {"type": "str", "required": True},
                        "raw_name": {"type": "str", "required": True},
                        "canonical_name": {"type": "str", "required": True},
                        "zh_name": {"type": "str", "default": ""},
                        "description": {"type": "str", "default": ""},
                        "required_level": {
                            "type": "str",
                            "required": True,
                            "enum": sorted(VALID_REQUIRED_LEVELS),
                        },
                    },
                },
            }
        },
    },
}


def _matches_type(value, type_name: str) -> bool:
    if type_name == "dict":
        return isinstance(value, dict)
    if type_name == "list":
        return isinstance(value, list)
    if type_name == "str":
        return isinstance(value, str)
    if type_name == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "float":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if type_name == "bool":
        return isinstance(value, bool)
    return True


def _format_path(path: str, field_name: str) -> str:
    if path:
        return f"{path}.{field_name}"
    return field_name


def apply_defaults(data, schema: dict):
    """按 schema 递归补默认值，不修改原对象"""
    if data is None:
        if "default" in schema:
            data = deepcopy(schema["default"])
        elif schema.get("type") == "dict":
            data = {}
        elif schema.get("type") == "list":
            data = []
        else:
            return data
    else:
        data = deepcopy(data)

    schema_type = schema.get("type")

    if schema_type == "dict":
        if not isinstance(data, dict):
            return data
        fields = schema.get("fields", {})
        for field_name, field_schema in fields.items():
            if field_name not in data and "default" in field_schema:
                data[field_name] = deepcopy(field_schema["default"])
            if field_name in data:
                data[field_name] = apply_defaults(data[field_name], field_schema)
        return data

    if schema_type == "list":
        if not isinstance(data, list):
            return data
        item_schema = schema.get("items")
        if item_schema:
            return [apply_defaults(item, item_schema) for item in data]
        return data

    return data


def validate_schema_data(data, schema: dict, path: str = "") -> list[str]:
    """按轻量 schema 校验结构、类型与枚举"""
    errors = []
    if data is None:
        if schema.get("required", False):
            errors.append(f"{path or 'root'} 缺失")
        return errors

    accepted_types = schema.get("types")
    schema_type = schema.get("type")
    if accepted_types is None and schema_type:
        accepted_types = [schema_type]

    if accepted_types:
        if not any(_matches_type(data, type_name) for type_name in accepted_types):
            accepted = " | ".join(accepted_types)
            errors.append(f"{path or 'root'} 类型无效，期望: {accepted}")
            return errors

    if "enum" in schema and data not in schema["enum"]:
        errors.append(f"{path or 'root'} 取值无效，可选: {schema['enum']}")

    if schema_type == "dict":
        fields = schema.get("fields", {})
        for field_name, field_schema in fields.items():
            child_path = _format_path(path, field_name)
            if field_name not in data:
                if field_schema.get("required", False):
                    errors.append(f"{child_path} 缺失")
                continue
            errors.extend(validate_schema_data(data[field_name], field_schema, child_path))
        return errors

    if schema_type == "list":
        item_schema = schema.get("items")
        if item_schema:
            for index, item in enumerate(data):
                errors.extend(validate_schema_data(item, item_schema, f"{path}[{index}]"))
        return errors

    return errors
