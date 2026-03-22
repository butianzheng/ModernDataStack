"""元数据校验、覆盖率统计与 DuckDB 快照刷新"""
from datetime import datetime

from ops.config_validator import (
    validate_domain_registry,
    validate_export,
    validate_field_dictionary,
    validate_quality_rules,
    validate_runtime,
    validate_sources,
)
from ops.db_connector import get_connection

VALID_REQUIRED_LEVELS = {"required", "optional"}
SYSTEM_RAW_COLUMNS = {"_loaded_at"}


def _is_blank(value) -> bool:
    return not str(value or "").strip()


def _pct(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round(numerator * 100.0 / denominator, 2)


def _dedupe(items: list[str]) -> list[str]:
    seen = set()
    results = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        results.append(item)
    return results


def _table_exists(conn, schema_name: str, table_name: str) -> bool:
    row = conn.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_schema = ? AND table_name = ?
        """,
        [schema_name, table_name],
    ).fetchone()
    return bool(row and row[0])


def _load_actual_columns(conn, schema_name: str, table_name: str) -> list[str]:
    rows = conn.execute(
        """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = ? AND table_name = ?
        ORDER BY ordinal_position
        """,
        [schema_name, table_name],
    ).fetchall()
    return [row[0] for row in rows]


def _validate_single_file_configs(metadata: dict) -> list[str]:
    return (
        validate_runtime(metadata.get("runtime_config") or {})
        + validate_sources(metadata.get("sources_config") or {})
        + validate_export(metadata.get("export_config") or {})
        + validate_quality_rules(metadata.get("quality_rules_config") or {})
        + validate_domain_registry(metadata.get("registry") or {})
        + validate_field_dictionary(metadata.get("field_dictionary") or {})
    )


def _build_field_maps(fields: list[dict]) -> tuple[dict, dict]:
    fields_by_domain = {}
    zh_mapping_by_domain = {}
    for item in fields:
        domain_name = item.get("domain")
        if not domain_name:
            continue
        fields_by_domain.setdefault(domain_name, []).append(item)
        canonical_name = (item.get("canonical_name") or "").strip()
        zh_name = (item.get("zh_name") or "").strip()
        if canonical_name and zh_name:
            zh_mapping_by_domain.setdefault(domain_name, {})[canonical_name] = zh_name
    return fields_by_domain, zh_mapping_by_domain


def _validate_static(metadata: dict) -> dict:
    blocking_errors = list(_validate_single_file_configs(metadata))
    warnings = []
    suggestions = []

    domains = metadata.get("domains") or []
    domain_map = metadata.get("domain_map") or {}
    sources = metadata.get("sources") or []
    source_map = metadata.get("source_map") or {}
    fields = metadata.get("fields") or []
    dbt_model_name_set = metadata.get("dbt_model_name_set") or set()

    if not domains:
        blocking_errors.append("domain_registry.yaml 缺少 domains 配置")

    registry_source_names = set()
    seen_domains = set()
    for index, item in enumerate(domains):
        prefix = f"domains[{index}]"
        domain_name = (item.get("domain") or "").strip()
        source_name = (item.get("source_name") or "").strip()
        stg_model = (item.get("stg_model") or "").strip()
        mart_models = item.get("mart_models") or []

        if not domain_name:
            blocking_errors.append(f"{prefix} domain 不能为空")
            continue

        if domain_name in seen_domains:
            blocking_errors.append(f"{prefix} domain '{domain_name}' 重复")
        seen_domains.add(domain_name)

        if source_name:
            registry_source_names.add(source_name)
            if source_name not in source_map:
                blocking_errors.append(
                    f"domain '{domain_name}' 绑定的 source '{source_name}' 未在 sources.yaml 中定义"
                )

        if stg_model and stg_model not in dbt_model_name_set:
            blocking_errors.append(
                f"domain '{domain_name}' 的 stg_model '{stg_model}' 未在 dbt_project/models 中找到"
            )

        for mart_model in mart_models:
            if mart_model not in dbt_model_name_set:
                blocking_errors.append(
                    f"domain '{domain_name}' 的 mart_model '{mart_model}' 未在 dbt_project/models 中找到"
                )

    for src in sources:
        source_name = (src.get("name") or "").strip()
        if source_name and source_name not in registry_source_names:
            blocking_errors.append(
                f"sources.yaml 中 source '{source_name}' 未在 domain_registry.yaml 注册"
            )

    if not fields:
        warnings.append("field_dictionary.yaml 当前没有 fields 条目")

    canonical_names_by_domain = {}
    zh_names_by_domain = {}
    domain_field_counts = {}

    for index, item in enumerate(fields):
        prefix = f"fields[{index}]"
        domain_name = (item.get("domain") or "").strip()
        raw_name = (item.get("raw_name") or "").strip()
        canonical_name = (item.get("canonical_name") or "").strip()
        zh_name = (item.get("zh_name") or "").strip()
        required_level = (item.get("required_level") or "").strip()

        if domain_name not in domain_map:
            blocking_errors.append(f"{prefix} domain '{domain_name}' 未在 domain_registry.yaml 注册")
            continue

        domain_field_counts[domain_name] = domain_field_counts.get(domain_name, 0) + 1
        is_core = bool(domain_map[domain_name].get("is_core", False))

        if required_level and required_level not in VALID_REQUIRED_LEVELS:
            blocking_errors.append(
                f"{prefix} required_level '{required_level}' 无效，可选: {sorted(VALID_REQUIRED_LEVELS)}"
            )

        if raw_name and canonical_name:
            seen_canonical_names = canonical_names_by_domain.setdefault(domain_name, {})
            if canonical_name in seen_canonical_names:
                other_index = seen_canonical_names[canonical_name]
                blocking_errors.append(
                    f"{prefix} canonical_name '{canonical_name}' 在 domain '{domain_name}' 内重复，首次出现于 fields[{other_index}]"
                )
            else:
                seen_canonical_names[canonical_name] = index

        if zh_name:
            seen_zh_names = zh_names_by_domain.setdefault(domain_name, {})
            if zh_name in seen_zh_names:
                other_index = seen_zh_names[zh_name]
                blocking_errors.append(
                    f"{prefix} zh_name '{zh_name}' 在 domain '{domain_name}' 内重复，首次出现于 fields[{other_index}]"
                )
            else:
                seen_zh_names[zh_name] = index
        elif is_core:
            blocking_errors.append(f"{prefix} 核心 domain '{domain_name}' 缺少 zh_name")
        else:
            warnings.append(f"{prefix} 非核心 domain '{domain_name}' 缺少 zh_name")

        if _is_blank(item.get("description")):
            warnings.append(f"{prefix} 缺少 description")

    for item in domains:
        domain_name = item.get("domain")
        if not domain_name:
            continue
        if domain_field_counts.get(domain_name, 0) == 0:
            if item.get("is_core"):
                blocking_errors.append(f"核心 domain '{domain_name}' 未配置任何字段字典")
            else:
                suggestions.append(f"domain '{domain_name}' 尚未配置字段字典，可补充 field_dictionary.yaml")

    return {
        "blocking_errors": blocking_errors,
        "warnings": warnings,
        "suggestions": suggestions,
    }


def compute_coverage_summary(metadata: dict) -> dict:
    """按 domain 统计字段字典覆盖率"""
    domains = metadata.get("domains") or []
    fields = metadata.get("fields") or []

    rows_by_domain = {}
    for item in domains:
        domain_name = item.get("domain")
        if not domain_name:
            continue
        rows_by_domain[domain_name] = {
            "domain": domain_name,
            "is_core": bool(item.get("is_core", False)),
            "source_name": item.get("source_name"),
            "stg_model": item.get("stg_model"),
            "raw_table": item.get("raw_table"),
            "field_total": 0,
            "zh_name_filled": 0,
            "description_filled": 0,
            "full_coverage_count": 0,
            "zh_name_coverage_pct": 0.0,
            "description_coverage_pct": 0.0,
            "full_coverage_pct": 0.0,
        }

    for item in fields:
        domain_name = item.get("domain")
        if domain_name not in rows_by_domain:
            continue

        row = rows_by_domain[domain_name]
        row["field_total"] += 1
        has_zh_name = not _is_blank(item.get("zh_name"))
        has_description = not _is_blank(item.get("description"))
        if has_zh_name:
            row["zh_name_filled"] += 1
        if has_description:
            row["description_filled"] += 1
        if has_zh_name and has_description:
            row["full_coverage_count"] += 1

    domain_rows = []
    for row in rows_by_domain.values():
        total = row["field_total"]
        row["zh_name_coverage_pct"] = _pct(row["zh_name_filled"], total)
        row["description_coverage_pct"] = _pct(row["description_filled"], total)
        row["full_coverage_pct"] = _pct(row["full_coverage_count"], total)
        domain_rows.append(row)

    domain_rows.sort(key=lambda item: (not item["is_core"], item["domain"]))

    core_rows = [item for item in domain_rows if item["is_core"]]
    non_core_rows = [item for item in domain_rows if not item["is_core"]]

    def _aggregate(rows: list[dict]) -> dict:
        field_total = sum(item["field_total"] for item in rows)
        zh_name_filled = sum(item["zh_name_filled"] for item in rows)
        description_filled = sum(item["description_filled"] for item in rows)
        full_coverage_count = sum(item["full_coverage_count"] for item in rows)
        return {
            "field_total": field_total,
            "zh_name_filled": zh_name_filled,
            "description_filled": description_filled,
            "full_coverage_count": full_coverage_count,
            "zh_name_coverage_pct": _pct(zh_name_filled, field_total),
            "description_coverage_pct": _pct(description_filled, field_total),
            "full_coverage_pct": _pct(full_coverage_count, field_total),
        }

    return {
        "domains": domain_rows,
        "overall": {
            "core": _aggregate(core_rows),
            "non_core": _aggregate(non_core_rows),
        },
    }


def _validate_coverage(metadata: dict, coverage_summary: dict) -> dict:
    blocking_errors = []
    warnings = []
    suggestions = []

    for item in coverage_summary.get("domains", []) or []:
        domain_name = item["domain"]
        if item["is_core"]:
            if item["field_total"] <= 0:
                blocking_errors.append(f"核心 domain '{domain_name}' 缺少字段字典，无法上线")
            elif item["full_coverage_pct"] < 100:
                blocking_errors.append(
                    f"核心 domain '{domain_name}' 字段字典未完整覆盖，当前双覆盖率 {item['full_coverage_pct']}%"
                )
        elif item["field_total"] > 0 and item["full_coverage_pct"] < 100:
            warnings.append(
                f"非核心 domain '{domain_name}' 字段字典未完整覆盖，当前双覆盖率 {item['full_coverage_pct']}%"
            )
        elif item["field_total"] == 0:
            suggestions.append(f"非核心 domain '{domain_name}' 尚未开始维护字段字典")

    return {
        "blocking_errors": blocking_errors,
        "warnings": warnings,
        "suggestions": suggestions,
    }


def detect_missing_raw_fields(metadata: dict) -> dict:
    """探测已落地 raw 表中的未登记字段"""
    blocking_errors = []
    warnings = []
    suggestions = []
    missing_fields = []

    domains = metadata.get("domains") or []
    fields = metadata.get("fields") or []
    runtime_config = metadata.get("runtime_config")

    registered_raw_names = {}
    for item in fields:
        domain_name = item.get("domain")
        raw_name = (item.get("raw_name") or "").strip()
        if not domain_name or not raw_name or raw_name.startswith("_"):
            continue
        registered_raw_names.setdefault(domain_name, set()).add(raw_name)

    try:
        conn = get_connection(read_only=True, runtime_config=runtime_config)
    except Exception as exc:
        return {
            "blocking_errors": [],
            "warnings": [],
            "suggestions": [f"无法连接 DuckDB，已跳过 raw 新字段探测: {exc}"],
            "missing_fields": [],
        }

    try:
        for item in domains:
            domain_name = item.get("domain")
            source_name = item.get("source_name")
            raw_table = item.get("raw_table")
            is_core = bool(item.get("is_core", False))

            if not domain_name:
                continue

            if not raw_table:
                suggestions.append(f"domain '{domain_name}' 未关联 raw_table，已跳过 raw 新字段探测")
                continue

            if not _table_exists(conn, "raw", raw_table):
                suggestions.append(f"raw 表 'raw.{raw_table}' 尚未落地，domain '{domain_name}' 暂无法探测新字段")
                continue

            actual_columns = [
                name for name in _load_actual_columns(conn, "raw", raw_table)
                if name not in SYSTEM_RAW_COLUMNS and not name.startswith("_")
            ]

            expected_columns = registered_raw_names.get(domain_name, set())
            for column_name in actual_columns:
                if column_name in expected_columns:
                    continue

                severity = "blocking" if is_core else "warning"
                missing_item = {
                    "domain": domain_name,
                    "source_name": source_name,
                    "raw_table": raw_table,
                    "column_name": column_name,
                    "severity": severity,
                }
                missing_fields.append(missing_item)

                message = f"domain '{domain_name}' 的 raw 表 'raw.{raw_table}' 发现未登记字段 '{column_name}'"
                if is_core:
                    blocking_errors.append(message)
                else:
                    warnings.append(message)

        return {
            "blocking_errors": blocking_errors,
            "warnings": warnings,
            "suggestions": suggestions,
            "missing_fields": missing_fields,
        }
    finally:
        conn.close()


def _validate_exports(metadata: dict, coverage_summary: dict) -> dict:
    blocking_errors = []
    warnings = []
    suggestions = []

    export_config = metadata.get("export_config") or {}
    exports = export_config.get("exports") or []
    model_domain_map = metadata.get("model_domain_map") or {}
    dbt_model_name_set = metadata.get("dbt_model_name_set") or set()
    fields_by_domain, zh_mapping_by_domain = _build_field_maps(metadata.get("fields") or [])
    coverage_by_domain = {
        item["domain"]: item for item in (coverage_summary.get("domains") or [])
    }

    runtime_config = metadata.get("runtime_config")
    conn = None
    conn_error = None
    try:
        conn = get_connection(read_only=True, runtime_config=runtime_config)
    except Exception as exc:
        conn_error = str(exc)

    try:
        for export_item in exports:
            if not export_item.get("enabled", True):
                continue

            export_name = export_item.get("name")
            source_model = export_item.get("source_model")
            source_schema = export_item.get("source_schema", "marts")
            header_mode = export_item.get("header_mode", "en")

            if source_model not in dbt_model_name_set:
                blocking_errors.append(
                    f"export '{export_name}' 的 source_model '{source_model}' 未在 dbt_project/models 中找到"
                )
                continue

            if header_mode == "en":
                continue

            owner_domains = model_domain_map.get(source_model) or []
            if not owner_domains:
                blocking_errors.append(
                    f"export '{export_name}' 开启中文列头，但 source_model '{source_model}' 未在 domain_registry.yaml 声明归属"
                )
                continue

            all_owner_fields = []
            canonical_mapping = {}
            core_owner_exists = False
            for domain_name in owner_domains:
                coverage_row = coverage_by_domain.get(domain_name, {})
                if coverage_row.get("is_core"):
                    core_owner_exists = True
                    if coverage_row.get("field_total", 0) <= 0 or coverage_row.get("full_coverage_pct", 0.0) < 100:
                        blocking_errors.append(
                            f"export '{export_name}' 依赖核心 domain '{domain_name}'，但其字段字典未完整覆盖"
                        )
                all_owner_fields.extend(fields_by_domain.get(domain_name, []))
                canonical_mapping.update(zh_mapping_by_domain.get(domain_name, {}))

            if not all_owner_fields:
                blocking_errors.append(
                    f"export '{export_name}' 开启中文列头，但归属 domain {owner_domains} 尚无字段字典"
                )
                continue

            if not canonical_mapping:
                blocking_errors.append(
                    f"export '{export_name}' 开启中文列头，但归属 domain {owner_domains} 尚无可用中文映射"
                )
                continue

            if conn_error:
                suggestions.append(
                    f"无法连接 DuckDB，已跳过 export '{export_name}' 的实际列映射检查: {conn_error}"
                )
                continue

            if not _table_exists(conn, source_schema, source_model):
                suggestions.append(
                    f"导出对象 '{source_schema}.{source_model}' 尚未落地，export '{export_name}' 暂无法校验实际列映射"
                )
                continue

            actual_columns = _load_actual_columns(conn, source_schema, source_model)
            missing_columns = [column for column in actual_columns if column not in canonical_mapping]
            for column_name in missing_columns:
                message = (
                    f"export '{export_name}' 的对象 '{source_schema}.{source_model}' 列 '{column_name}' 缺少中文映射"
                )
                if core_owner_exists:
                    blocking_errors.append(message)
                else:
                    warnings.append(message)

        return {
            "blocking_errors": blocking_errors,
            "warnings": warnings,
            "suggestions": suggestions,
        }
    finally:
        if conn is not None:
            conn.close()


def _build_priority_items(coverage_summary: dict, missing_fields: list[dict]) -> list[dict]:
    missing_count_by_domain = {}
    for item in missing_fields:
        missing_count_by_domain[item["domain"]] = missing_count_by_domain.get(item["domain"], 0) + 1

    domain_rows = coverage_summary.get("domains") or []
    priority_items = []
    for row in domain_rows:
        missing_count = missing_count_by_domain.get(row["domain"], 0)
        field_total = int(row.get("field_total", 0))
        full_coverage_pct = float(row.get("full_coverage_pct", 0.0))
        is_core = bool(row.get("is_core", False))
        issue_types = []

        if missing_count > 0:
            issue_types.append("missing_raw_fields")
        if field_total <= 0:
            issue_types.append("no_dictionary")
        elif full_coverage_pct < 100:
            issue_types.append("coverage_gap")

        if not issue_types:
            continue

        if is_core and ("missing_raw_fields" in issue_types or "no_dictionary" in issue_types or "coverage_gap" in issue_types):
            priority_level = "P1"
            priority_rank = 1
        elif "missing_raw_fields" in issue_types:
            priority_level = "P2"
            priority_rank = 2
        else:
            priority_level = "P3"
            priority_rank = 3

        reason_parts = []
        if "missing_raw_fields" in issue_types:
            reason_parts.append(f"{missing_count} 个未登记 raw 字段")
        if "no_dictionary" in issue_types:
            reason_parts.append("尚未开始维护字段字典")
        elif "coverage_gap" in issue_types:
            reason_parts.append(f"双覆盖率 {full_coverage_pct}%")

        recommended_action = (
            "先补充 field_dictionary.yaml 并重新执行 metadata_cli validate"
            if "missing_raw_fields" in issue_types or "no_dictionary" in issue_types
            else "优先补齐 zh_name/description 后重新执行 metadata_cli validate"
        )

        priority_items.append(
            {
                "domain": row["domain"],
                "is_core": is_core,
                "priority_level": priority_level,
                "priority_rank": priority_rank,
                "issue_types": issue_types,
                "missing_field_count": missing_count,
                "field_total": field_total,
                "full_coverage_pct": full_coverage_pct,
                "reason": "，".join(reason_parts),
                "recommended_action": recommended_action,
                "summary": (
                    f"{priority_level} {'核心' if is_core else '非核心'} domain '{row['domain']}'："
                    f"{'，'.join(reason_parts)}"
                ),
            }
        )

    priority_items.sort(
        key=lambda item: (
            item["priority_rank"],
            -item["missing_field_count"],
            item["full_coverage_pct"],
            item["domain"],
        )
    )
    for index, item in enumerate(priority_items, start=1):
        item["order"] = index
    return priority_items


def _build_priority_suggestions(priority_items: list[dict]) -> list[str]:
    return [item["summary"] for item in priority_items[:3]]


def validate(metadata: dict) -> dict:
    """执行 P2 元数据校验，返回结构化结果"""
    static_result = _validate_static(metadata)
    coverage_summary = compute_coverage_summary(metadata)
    coverage_result = _validate_coverage(metadata, coverage_summary)
    missing_field_result = detect_missing_raw_fields(metadata)
    export_result = _validate_exports(metadata, coverage_summary)
    priority_items = _build_priority_items(coverage_summary, missing_field_result["missing_fields"])

    blocking_errors = (
        static_result["blocking_errors"]
        + coverage_result["blocking_errors"]
        + missing_field_result["blocking_errors"]
        + export_result["blocking_errors"]
    )
    warnings = (
        static_result["warnings"]
        + coverage_result["warnings"]
        + missing_field_result["warnings"]
        + export_result["warnings"]
    )
    suggestions = (
        static_result["suggestions"]
        + coverage_result["suggestions"]
        + missing_field_result["suggestions"]
        + export_result["suggestions"]
        + _build_priority_suggestions(priority_items)
    )

    return {
        "passed": len(blocking_errors) == 0,
        "blocking_errors": _dedupe(blocking_errors),
        "warnings": _dedupe(warnings),
        "suggestions": _dedupe(suggestions),
        "coverage_summary": coverage_summary,
        "missing_fields": missing_field_result["missing_fields"],
        "priority_items": priority_items,
    }


def _ensure_metadata_tables(conn):
    conn.execute("CREATE SCHEMA IF NOT EXISTS meta")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS meta.meta_field_dictionary (
            domain            VARCHAR NOT NULL,
            raw_name          VARCHAR NOT NULL,
            canonical_name    VARCHAR NOT NULL,
            zh_name           VARCHAR,
            description       VARCHAR,
            required_level    VARCHAR NOT NULL,
            is_core           BOOLEAN NOT NULL,
            source_name       VARCHAR,
            stg_model         VARCHAR,
            loaded_at         TIMESTAMP NOT NULL DEFAULT current_timestamp,
            metadata_version  VARCHAR NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS meta.meta_coverage_summary (
            domain                    VARCHAR NOT NULL,
            is_core                   BOOLEAN NOT NULL,
            source_name               VARCHAR,
            stg_model                 VARCHAR,
            raw_table                 VARCHAR,
            field_total               INTEGER NOT NULL,
            zh_name_filled            INTEGER NOT NULL,
            description_filled        INTEGER NOT NULL,
            full_coverage_count       INTEGER NOT NULL,
            zh_name_coverage_pct      DOUBLE NOT NULL,
            description_coverage_pct  DOUBLE NOT NULL,
            full_coverage_pct         DOUBLE NOT NULL,
            loaded_at                 TIMESTAMP NOT NULL DEFAULT current_timestamp,
            metadata_version          VARCHAR NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS meta.meta_missing_fields (
            domain            VARCHAR NOT NULL,
            source_name       VARCHAR,
            raw_table         VARCHAR,
            column_name       VARCHAR NOT NULL,
            severity          VARCHAR NOT NULL,
            detected_at       TIMESTAMP NOT NULL DEFAULT current_timestamp,
            metadata_version  VARCHAR NOT NULL
        )
        """
    )


def refresh_metadata(metadata: dict, metadata_version: str | None = None, loaded_at: str | None = None) -> dict:
    """刷新 DuckDB 字段字典运行时快照"""
    loaded_at = loaded_at or datetime.now().replace(microsecond=0).isoformat(sep=" ")
    metadata_version = metadata_version or datetime.now().strftime("%Y%m%d%H%M%S")
    fields = metadata.get("fields") or []
    runtime_config = metadata.get("runtime_config")

    conn = get_connection(runtime_config=runtime_config)
    try:
        _ensure_metadata_tables(conn)
        conn.execute("DELETE FROM meta.meta_field_dictionary")

        rows = []
        for item in fields:
            rows.append(
                [
                    item.get("domain"),
                    item.get("raw_name"),
                    item.get("canonical_name"),
                    item.get("zh_name"),
                    item.get("description"),
                    item.get("required_level"),
                    bool(item.get("is_core", False)),
                    item.get("source_name"),
                    item.get("stg_model"),
                    loaded_at,
                    metadata_version,
                ]
            )

        if rows:
            conn.executemany(
                """
                INSERT INTO meta.meta_field_dictionary (
                    domain, raw_name, canonical_name, zh_name, description,
                    required_level, is_core, source_name, stg_model, loaded_at, metadata_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

        row_count = conn.execute("SELECT COUNT(*) FROM meta.meta_field_dictionary").fetchone()[0]
        return {
            "row_count": int(row_count),
            "metadata_version": metadata_version,
            "loaded_at": loaded_at,
        }
    finally:
        conn.close()


def refresh_coverage_summary(
    coverage_summary: dict,
    metadata_version: str | None = None,
    loaded_at: str | None = None,
    runtime_config: dict | None = None,
) -> dict:
    """刷新覆盖率汇总快照表"""
    loaded_at = loaded_at or datetime.now().replace(microsecond=0).isoformat(sep=" ")
    metadata_version = metadata_version or datetime.now().strftime("%Y%m%d%H%M%S")
    rows = coverage_summary.get("domains") or []

    conn = get_connection(runtime_config=runtime_config)
    try:
        _ensure_metadata_tables(conn)
        conn.execute("DELETE FROM meta.meta_coverage_summary")

        payload = []
        for item in rows:
            payload.append(
                [
                    item.get("domain"),
                    bool(item.get("is_core", False)),
                    item.get("source_name"),
                    item.get("stg_model"),
                    item.get("raw_table"),
                    int(item.get("field_total", 0)),
                    int(item.get("zh_name_filled", 0)),
                    int(item.get("description_filled", 0)),
                    int(item.get("full_coverage_count", 0)),
                    float(item.get("zh_name_coverage_pct", 0.0)),
                    float(item.get("description_coverage_pct", 0.0)),
                    float(item.get("full_coverage_pct", 0.0)),
                    loaded_at,
                    metadata_version,
                ]
            )

        if payload:
            conn.executemany(
                """
                INSERT INTO meta.meta_coverage_summary (
                    domain, is_core, source_name, stg_model, raw_table,
                    field_total, zh_name_filled, description_filled, full_coverage_count,
                    zh_name_coverage_pct, description_coverage_pct, full_coverage_pct,
                    loaded_at, metadata_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                payload,
            )

        row_count = conn.execute("SELECT COUNT(*) FROM meta.meta_coverage_summary").fetchone()[0]
        return {
            "row_count": int(row_count),
            "metadata_version": metadata_version,
            "loaded_at": loaded_at,
        }
    finally:
        conn.close()


def refresh_missing_fields(
    missing_fields: list[dict],
    metadata_version: str | None = None,
    detected_at: str | None = None,
    runtime_config: dict | None = None,
) -> dict:
    """刷新未登记字段快照表"""
    detected_at = detected_at or datetime.now().replace(microsecond=0).isoformat(sep=" ")
    metadata_version = metadata_version or datetime.now().strftime("%Y%m%d%H%M%S")

    conn = get_connection(runtime_config=runtime_config)
    try:
        _ensure_metadata_tables(conn)
        conn.execute("DELETE FROM meta.meta_missing_fields")

        payload = []
        for item in missing_fields:
            payload.append(
                [
                    item.get("domain"),
                    item.get("source_name"),
                    item.get("raw_table"),
                    item.get("column_name"),
                    item.get("severity"),
                    detected_at,
                    metadata_version,
                ]
            )

        if payload:
            conn.executemany(
                """
                INSERT INTO meta.meta_missing_fields (
                    domain, source_name, raw_table, column_name, severity, detected_at, metadata_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                payload,
            )

        row_count = conn.execute("SELECT COUNT(*) FROM meta.meta_missing_fields").fetchone()[0]
        return {
            "row_count": int(row_count),
            "metadata_version": metadata_version,
            "detected_at": detected_at,
        }
    finally:
        conn.close()
