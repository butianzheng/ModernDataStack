"""配置校验 - 单文件 schema 与基础语义校验"""
import logging
import os

from ops.config_loader import (
    get_project_root,
    load_domain_registry,
    load_export,
    load_field_dictionary,
    load_quality_rules,
    load_runtime,
    load_sources,
)
from ops.config_schema import (
    CONFIG_SCHEMAS,
    VALID_EXPORT_FORMATS,
    VALID_EXPORT_HEADER_MODES,
    VALID_LOAD_MODES,
    VALID_REQUIRED_LEVELS,
    VALID_SCHEMA_SYNC_ACTIONS,
    VALID_SOURCE_TYPES,
    apply_defaults,
    validate_schema_data,
)

logger = logging.getLogger("offline_data_platform")


def _resolve_project_path(path_value: str) -> str:
    if os.path.isabs(path_value):
        return path_value
    return os.path.join(get_project_root(), path_value)


def normalize_config(config_name: str, config: dict | None) -> dict:
    """按轻量 schema 补默认值，保持 loader 之外的调用可复用"""
    schema = CONFIG_SCHEMAS[config_name]
    return apply_defaults(config or {}, schema)


def _validate_schema(config_name: str, config: dict | None, file_name: str) -> tuple[dict, list[str]]:
    normalized = normalize_config(config_name, config)
    errors = validate_schema_data(normalized, CONFIG_SCHEMAS[config_name])
    return normalized, [f"{file_name} {error}" for error in errors]


def validate_runtime(config: dict) -> list:
    """校验 runtime.yaml"""
    normalized, errors = _validate_schema("runtime", config, "runtime.yaml")
    if not normalized:
        return ["runtime.yaml 为空"]

    paths = normalized.get("paths", {})
    for key in ["duckdb_file", "log_dir", "export_dir"]:
        if not str(paths.get(key, "")).strip():
            errors.append(f"runtime.yaml paths '{key}' 不能为空")

    schema_sync = normalized.get("schema_sync", {}) or {}
    action = schema_sync.get("on_type_change")
    if action and action not in VALID_SCHEMA_SYNC_ACTIONS:
        errors.append(
            f"runtime.yaml schema_sync.on_type_change '{action}' 无效，可选: {VALID_SCHEMA_SYNC_ACTIONS}"
        )

    return errors


def validate_sources(config: dict) -> list:
    """校验 sources.yaml"""
    normalized, errors = _validate_schema("sources", config, "sources.yaml")
    sources = normalized.get("sources")
    if sources is None:
        return ["sources.yaml 缺少 'sources' 列表"]

    for i, src in enumerate(sources):
        prefix = f"sources[{i}]({src.get('name', '?')})"

        if src.get("source_type") not in VALID_SOURCE_TYPES:
            errors.append(f"{prefix} source_type '{src.get('source_type')}' 无效，可选: {VALID_SOURCE_TYPES}")

        if src.get("load_mode") not in VALID_LOAD_MODES:
            errors.append(f"{prefix} load_mode '{src.get('load_mode')}' 无效，可选: {VALID_LOAD_MODES}")

        if src.get("load_mode") == "timestamp_incremental" and not str(src.get("incremental_key", "")).strip():
            errors.append(f"{prefix} timestamp_incremental 模式需要 'incremental_key'")

        if src.get("load_mode") == "upsert" and not str(src.get("primary_key", "")).strip():
            errors.append(f"{prefix} upsert 模式需要 'primary_key'")

        if src.get("source_type") == "db2" and not str(src.get("source_table", "")).strip():
            errors.append(f"{prefix} db2 类型需要 'source_table'")

        if src.get("source_type") in ("csv", "excel"):
            file_path_value = str(src.get("file_path", "")).strip()
            if not file_path_value:
                errors.append(f"{prefix} 文件类型数据源需要 'file_path'")
            else:
                file_path = _resolve_project_path(file_path_value)
                if not os.path.isfile(file_path):
                    errors.append(f"{prefix} 文件不存在: {src['file_path']}")

        if src.get("source_type") == "db2_mock":
            mock_file_value = str(src.get("mock_file", "")).strip()
            if not mock_file_value:
                errors.append(f"{prefix} db2_mock 类型需要 'mock_file'")
            else:
                mock_file = _resolve_project_path(mock_file_value)
                if not os.path.isfile(mock_file):
                    errors.append(f"{prefix} mock_file 不存在: {src['mock_file']}")

    return errors


def validate_export(config: dict) -> list:
    """校验 export.yaml"""
    normalized, errors = _validate_schema("export", config, "export.yaml")
    exports = normalized.get("exports")
    if exports is None:
        return ["export.yaml 缺少 'exports' 列表"]

    for i, exp in enumerate(exports):
        prefix = f"exports[{i}]({exp.get('name', '?')})"

        if exp.get("format") not in VALID_EXPORT_FORMATS:
            errors.append(f"{prefix} format '{exp.get('format')}' 无效，可选: {VALID_EXPORT_FORMATS}")

        header_mode = exp.get("header_mode", "en")
        if header_mode not in VALID_EXPORT_HEADER_MODES:
            errors.append(
                f"{prefix} header_mode '{header_mode}' 无效，可选: {VALID_EXPORT_HEADER_MODES}"
            )

        if not str(exp.get("output_path", "")).strip():
            errors.append(f"{prefix} output_path 不能为空")

        if not str(exp.get("file_name_pattern", "")).strip():
            errors.append(f"{prefix} file_name_pattern 不能为空")

    return errors


def validate_quality_rules(config: dict) -> list:
    """校验 quality_rules.yaml"""
    normalized, errors = _validate_schema("quality_rules", config, "quality_rules.yaml")
    rules = normalized.get("quality_rules")
    if rules is None:
        return ["quality_rules.yaml 缺少 'quality_rules' 配置"]

    for i, rule in enumerate(rules.get("metric_checks", []) or []):
        prefix = f"metric_checks[{i}]"
        metric_sql = str(rule.get("metric_sql", "")).strip()
        if metric_sql and not metric_sql.lower().startswith("select"):
            errors.append(f"{prefix} metric_sql 必须以 SELECT 开头")

    return errors


def validate_domain_registry(config: dict) -> list:
    """校验 domain_registry.yaml"""
    normalized, errors = _validate_schema("domain_registry", config, "domain_registry.yaml")
    for i, item in enumerate(normalized.get("domains", []) or []):
        prefix = f"domains[{i}]({item.get('domain', '?')})"
        if not isinstance(item.get("mart_models"), list):
            errors.append(f"{prefix} mart_models 必须为列表")
        if not isinstance(item.get("is_core"), bool):
            errors.append(f"{prefix} is_core 必须为布尔值")
    return errors


def validate_field_dictionary(config: dict) -> list:
    """校验 field_dictionary.yaml"""
    normalized, errors = _validate_schema("field_dictionary", config, "field_dictionary.yaml")
    for i, item in enumerate(normalized.get("fields", []) or []):
        prefix = f"fields[{i}]({item.get('canonical_name', '?')})"
        required_level = item.get("required_level")
        if required_level not in VALID_REQUIRED_LEVELS:
            errors.append(
                f"{prefix} required_level '{required_level}' 无效，可选: {sorted(VALID_REQUIRED_LEVELS)}"
            )
    return errors


def validate_all_configs() -> dict:
    """校验所有配置文件，返回 {passed: bool, errors: [...]}"""
    validations = [
        ("runtime.yaml", load_runtime, validate_runtime),
        ("sources.yaml", load_sources, validate_sources),
        ("export.yaml", load_export, validate_export),
        ("quality_rules.yaml", load_quality_rules, validate_quality_rules),
        ("domain_registry.yaml", load_domain_registry, validate_domain_registry),
        ("field_dictionary.yaml", load_field_dictionary, validate_field_dictionary),
    ]

    all_errors = []
    for file_name, loader, validator in validations:
        try:
            all_errors.extend(validator(loader()))
        except Exception as exc:
            all_errors.append(f"{file_name} 加载失败: {exc}")

    for err in all_errors:
        logger.error(f"  配置校验: {err}")

    return {"passed": len(all_errors) == 0, "errors": all_errors}
