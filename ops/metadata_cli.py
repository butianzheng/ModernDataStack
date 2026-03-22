"""元数据 CLI"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ops.config_loader import get_project_root
from ops.metadata_loader import load_project_context
from ops.metadata_p3 import export_metadata_assets, refresh_analysis_views, sync_dbt_docs
from ops.metadata_validator import (
    refresh_coverage_summary,
    refresh_metadata,
    refresh_missing_fields,
    validate,
)


LOCK_ERROR_MARKERS = (
    "Could not set lock on file",
    "Conflicting lock is held",
)


def _write_yaml(path: Path, payload: dict):
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _write_generated_cache(command: str, project_context: dict, result: dict, text_report: str | None = None):
    output_dir = Path(project_context["generated_metadata_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    file_stem = command.replace("-", "_")
    json_path = output_dir / f"{file_stem}_latest.json"
    text_path = output_dir / f"{file_stem}_latest.txt"
    result["generated_artifacts"] = [str(json_path), str(text_path)]
    if text_report is None:
        title = "Metadata Validate" if command == "validate" else "Metadata Doctor"
        text_report = _format_text_report(title, result)
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    text_path.write_text(text_report, encoding="utf-8")


def _scaffold_source(source: str, domain: str, raw_table: str) -> dict:
    project_root = Path(get_project_root())
    output_dir = project_root / "scaffolds" / source
    output_dir.mkdir(parents=True, exist_ok=True)

    source_snippet = {
        "sources": [
            {
                "name": source,
                "enabled": True,
                "source_type": "csv",
                "file_path": f"data/{source}.csv",
                "raw_table": raw_table,
                "load_mode": "full_refresh",
                "primary_key": "ID",
            }
        ]
    }
    field_template = {
        "fields": [
            {
                "domain": domain,
                "raw_name": "ID",
                "canonical_name": "id",
                "zh_name": "",
                "description": "",
                "required_level": "required",
            }
        ]
    }

    target_stg_path = project_root / "dbt_project" / "models" / "staging" / f"stg_{source}.sql"
    scaffold_stg_path = output_dir / f"stg_{source}.sql"
    stg_sql = (
        f"-- stg_{source}: {domain} 标准化\n"
        "SELECT\n"
        "    ID AS id\n"
        f"FROM {{{{ source('raw', '{raw_table}') }}}}\n"
    )

    _write_yaml(output_dir / "sources.yaml.snippet", source_snippet)
    _write_yaml(output_dir / "field_dictionary.yaml.template", field_template)
    scaffold_stg_path.write_text(stg_sql, encoding="utf-8")

    warnings = []
    if target_stg_path.exists():
        warnings.append(f"{target_stg_path} 已存在，未覆盖现有 stg SQL")

    return {
        "passed": True,
        "blocking_errors": [],
        "warnings": warnings,
        "suggestions": [
            "请将 sources.yaml.snippet 合并到 conf/sources.yaml",
            "请补全 field_dictionary.yaml.template 中的字段字典",
            "完成后执行 metadata_cli validate，再验证导出 header_mode",
        ],
        "output_dir": str(output_dir),
        "generated_files": [
            str(output_dir / "sources.yaml.snippet"),
            str(output_dir / "field_dictionary.yaml.template"),
            str(scaffold_stg_path),
        ],
    }


def _refresh_runtime_tables(project_context: dict, result: dict, refresh_field_dictionary: bool) -> dict:
    loaded_at = result.get("loaded_at") or None
    metadata_version = None
    runtime_config = project_context.get("runtime_config")

    refresh_result = {
        "field_dictionary": None,
        "coverage_summary": None,
        "missing_fields": None,
    }

    coverage_refresh = refresh_coverage_summary(
        result["coverage_summary"],
        runtime_config=runtime_config,
    )
    metadata_version = coverage_refresh["metadata_version"]
    loaded_at = coverage_refresh["loaded_at"]
    refresh_result["coverage_summary"] = coverage_refresh

    missing_refresh = refresh_missing_fields(
        result["missing_fields"],
        metadata_version=metadata_version,
        detected_at=loaded_at,
        runtime_config=runtime_config,
    )
    refresh_result["missing_fields"] = missing_refresh

    if refresh_field_dictionary:
        refresh_result["field_dictionary"] = refresh_metadata(
            project_context,
            metadata_version=metadata_version,
            loaded_at=loaded_at,
        )

    return refresh_result


def _is_duckdb_lock_error(exc: Exception) -> bool:
    message = str(exc or "")
    return any(marker in message for marker in LOCK_ERROR_MARKERS)


def _refresh_runtime_tables_with_retry(
    project_context: dict,
    result: dict,
    refresh_field_dictionary: bool,
    max_attempts: int = 3,
    wait_seconds: float = 0.3,
) -> dict:
    for attempt in range(1, max_attempts + 1):
        try:
            return _refresh_runtime_tables(
                project_context,
                result,
                refresh_field_dictionary=refresh_field_dictionary,
            )
        except Exception as exc:
            if not _is_duckdb_lock_error(exc) or attempt >= max_attempts:
                raise
            time.sleep(wait_seconds * attempt)


def _format_text_report(title: str, result: dict) -> str:
    lines = [
        f"=== {title} ===",
        f"状态: {'PASS' if result['passed'] else 'FAIL'}",
        f"阻断项: {len(result['blocking_errors'])}",
        f"告警项: {len(result['warnings'])}",
        f"建议项: {len(result['suggestions'])}",
        "",
        "覆盖率摘要:",
    ]

    overall = (result.get("coverage_summary") or {}).get("overall") or {}
    core = overall.get("core", {})
    non_core = overall.get("non_core", {})
    lines.append(
        f"- 核心对象双覆盖率: {core.get('full_coverage_pct', 0.0)}%"
        f" ({core.get('full_coverage_count', 0)}/{core.get('field_total', 0)})"
    )
    lines.append(
        f"- 非核心对象双覆盖率: {non_core.get('full_coverage_pct', 0.0)}%"
        f" ({non_core.get('full_coverage_count', 0)}/{non_core.get('field_total', 0)})"
    )

    for item in (result.get("coverage_summary") or {}).get("domains", []):
        lines.append(
            f"- {item['domain']} [{'core' if item['is_core'] else 'non-core'}]: "
            f"总字段={item['field_total']} 中文名={item['zh_name_filled']} "
            f"说明={item['description_filled']} 双覆盖={item['full_coverage_count']} "
            f"双覆盖率={item['full_coverage_pct']}%"
        )

    lines.append("")
    lines.append("待补 raw 字段:")
    if result.get("missing_fields"):
        for item in result["missing_fields"]:
            lines.append(
                f"- {item['domain']} / raw.{item['raw_table']} / {item['column_name']} / {item['severity']}"
            )
    else:
        lines.append("- 无")

    lines.append("")
    lines.append("优先处理对象:")
    if result.get("priority_items"):
        for item in result["priority_items"][:5]:
            lines.append(
                f"- {item['order']}. {item['priority_level']} {item['domain']} "
                f"[{'core' if item['is_core'] else 'non-core'}]: {item['reason']}；"
                f"建议：{item['recommended_action']}"
            )
    else:
        lines.append("- 无")

    if result.get("blocking_errors"):
        lines.append("")
        lines.append("阻断项:")
        for item in result["blocking_errors"]:
            lines.append(f"- {item}")

    if result.get("warnings"):
        lines.append("")
        lines.append("告警项:")
        for item in result["warnings"]:
            lines.append(f"- {item}")

    if result.get("suggestions"):
        lines.append("")
        lines.append("建议:")
        for item in result["suggestions"]:
            lines.append(f"- {item}")

    lines.append("")
    lines.append("下一步:")
    if result["blocking_errors"]:
        lines.append("- 先处理阻断项，再重新执行 metadata_cli validate")
    elif result["warnings"]:
        lines.append("- 建议先处理告警项，再继续导出、补文档或刷新中文视图")
    else:
        lines.append("- 当前元数据状态正常，可继续执行导出、dbt docs 或中文视图刷新")

    return "\n".join(lines)


def _format_p3_text_report(title: str, result: dict) -> str:
    lines = [
        f"=== {title} ===",
        f"状态: {'PASS' if result.get('passed') else 'FAIL'}",
    ]

    for key in ["updated_count", "field_count", "domain_count", "core_handbook_count", "priority_item_count", "template_file_count"]:
        if key in result:
            lines.append(f"{key}: {result[key]}")

    if result.get("generated_models") is not None:
        lines.append(f"generated_models: {len(result.get('generated_models') or [])}")
    if result.get("generated_files") is not None:
        lines.append(f"generated_files: {len(result.get('generated_files') or [])}")
    if result.get("output_dir"):
        lines.append(f"output_dir: {result['output_dir']}")

    if result.get("blocking_errors"):
        lines.append("")
        lines.append("阻断项:")
        for item in result["blocking_errors"]:
            lines.append(f"- {item}")

    if result.get("warnings"):
        lines.append("")
        lines.append("告警项:")
        for item in result["warnings"]:
            lines.append(f"- {item}")

    if result.get("updated_columns"):
        lines.append("")
        lines.append("补充字段:")
        for item in result["updated_columns"][:20]:
            lines.append(f"- {item['model']}.{item['column']}")

    if result.get("files"):
        lines.append("")
        lines.append("产物:")
        for item in result["files"][:20]:
            lines.append(f"- {item}")

    if result.get("priority_items"):
        lines.append("")
        lines.append("优先处理对象:")
        for item in result["priority_items"][:5]:
            lines.append(f"- {item['priority_level']} {item['domain']}: {item['reason']}")

    return "\n".join(lines)


def _run_validate(emit_json: bool) -> int:
    project_context = load_project_context()
    result = validate(project_context)
    try:
        result["refresh"] = _refresh_runtime_tables_with_retry(
            project_context,
            result,
            refresh_field_dictionary=result["passed"],
        )
    except Exception as exc:
        result["passed"] = False
        result["blocking_errors"] = list(result["blocking_errors"]) + [f"DuckDB 元数据表刷新失败: {exc}"]
        result["refresh"] = None
        if _is_duckdb_lock_error(exc):
            result["suggestions"] = list(result["suggestions"]) + [
                "请确认没有其他 metadata/dbt 进程占用 DuckDB 后重试"
            ]

    refresh_result = result.get("refresh") or {}
    if not result["passed"] and refresh_result.get("field_dictionary") is None:
        result["suggestions"] = list(result["suggestions"]) + [
            "修复 blocking_errors 后重新执行 metadata_cli validate 刷新字段字典快照"
        ]

    _write_generated_cache("validate", project_context, result)

    if emit_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(_format_text_report("Metadata Validate", result))
    return 0 if result["passed"] else 1


def _run_doctor(emit_json: bool) -> int:
    project_context = load_project_context()
    result = validate(project_context)
    try:
        result["refresh"] = _refresh_runtime_tables_with_retry(
            project_context,
            result,
            refresh_field_dictionary=False,
        )
    except Exception as exc:
        result["passed"] = False
        result["blocking_errors"] = list(result["blocking_errors"]) + [f"DuckDB 元数据表刷新失败: {exc}"]
        result["refresh"] = None
        if _is_duckdb_lock_error(exc):
            result["suggestions"] = list(result["suggestions"]) + [
                "请确认没有其他 metadata/dbt 进程占用 DuckDB 后重试"
            ]

    _write_generated_cache("doctor", project_context, result)

    if emit_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(_format_text_report("Metadata Doctor", result))
    return 0 if result["passed"] else 1


def _run_sync_dbt_docs(emit_json: bool) -> int:
    project_context = load_project_context()
    result = sync_dbt_docs(project_context)
    text_report = _format_p3_text_report("Metadata Sync DBT Docs", result)
    _write_generated_cache("sync-dbt-docs", project_context, result, text_report=text_report)

    if emit_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(text_report)
    return 0 if result["passed"] else 1


def _run_refresh_analysis_views(emit_json: bool, force: bool, skip_dbt_build: bool) -> int:
    project_context = load_project_context()
    result = refresh_analysis_views(project_context, force=force, skip_dbt_build=skip_dbt_build)
    text_report = _format_p3_text_report("Metadata Refresh Analysis Views", result)
    _write_generated_cache("refresh-analysis-views", project_context, result, text_report=text_report)

    if emit_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(text_report)
    return 0 if result["passed"] else 1


def _run_export_assets(emit_json: bool, domain: str | None, core_only: bool) -> int:
    project_context = load_project_context()
    result = export_metadata_assets(project_context, domain=domain, core_only=core_only)
    text_report = _format_p3_text_report("Metadata Export Assets", result)
    _write_generated_cache("export-assets", project_context, result, text_report=text_report)

    if emit_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(text_report)
    return 0 if result["passed"] else 1


def main():
    parser = argparse.ArgumentParser(description="元数据增强层 CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="执行元数据校验并刷新快照表")
    validate_parser.add_argument("--json", action="store_true", help="输出 JSON 结果")

    doctor_parser = subparsers.add_parser("doctor", help="输出元数据健康摘要")
    doctor_parser.add_argument("--json", action="store_true", help="输出 JSON 结果")

    sync_dbt_docs_parser = subparsers.add_parser("sync-dbt-docs", help="仅补 dbt yml 中为空的 description")
    sync_dbt_docs_parser.add_argument("--json", action="store_true", help="输出 JSON 结果")

    refresh_analysis_parser = subparsers.add_parser("refresh-analysis-views", help="生成并刷新核心中文分析视图")
    refresh_analysis_parser.add_argument("--json", action="store_true", help="输出 JSON 结果")
    refresh_analysis_parser.add_argument("--force", action="store_true", help="覆盖已存在但内容不同的 analysis view SQL")
    refresh_analysis_parser.add_argument("--skip-dbt-build", action="store_true", help="只生成 SQL，不执行 dbt build")

    export_assets_parser = subparsers.add_parser("export-assets", help="导出字段字典与 domain 交付产物")
    export_assets_parser.add_argument("--json", action="store_true", help="输出 JSON 结果")
    export_assets_parser.add_argument("--domain", help="仅导出指定 domain")
    export_assets_parser.add_argument("--core-only", action="store_true", help="仅导出核心 domain")

    scaffold_parser = subparsers.add_parser("scaffold-source", help="生成最小 source 骨架")
    scaffold_parser.add_argument("--source", required=True, help="source 名称")
    scaffold_parser.add_argument("--domain", required=True, help="domain 名称")
    scaffold_parser.add_argument("--raw-table", required=True, help="raw 表名")

    args = parser.parse_args()

    if args.command == "validate":
        return _run_validate(args.json)

    if args.command == "doctor":
        return _run_doctor(args.json)

    if args.command == "sync-dbt-docs":
        return _run_sync_dbt_docs(args.json)

    if args.command == "refresh-analysis-views":
        return _run_refresh_analysis_views(args.json, args.force, args.skip_dbt_build)

    if args.command == "export-assets":
        return _run_export_assets(args.json, args.domain, args.core_only)

    result = _scaffold_source(args.source, args.domain, args.raw_table)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
