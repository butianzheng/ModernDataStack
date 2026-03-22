"""P3 元数据增强能力：dbt docs 补缺、中文分析视图、metadata 导出"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from ops.db_connector import get_connection
from ops.dbt_utils import run_dbt_command
from ops.metadata_validator import validate


def format_bilingual_name(canonical_name: str, zh_name: str | None) -> str:
    canonical_name = str(canonical_name or "").strip()
    zh_name = str(zh_name or "").strip()
    if zh_name:
        return f"{zh_name}({canonical_name})"
    return canonical_name


def format_bilingual_description(field_item: dict) -> str:
    canonical_name = field_item.get("canonical_name")
    zh_name = field_item.get("zh_name")
    description = str(field_item.get("description") or "").strip()
    label = format_bilingual_name(canonical_name, zh_name)
    if description:
        return f"{label}：{description}"
    return label


def _normalize_signature(field_item: dict) -> tuple[str, str]:
    return (
        str(field_item.get("zh_name") or "").strip(),
        str(field_item.get("description") or "").strip(),
    )


def _pick_preferred_conflict_candidate(candidates: list[dict], owner_domains: list[str]) -> dict | None:
    if not candidates:
        return None

    zh_names = {str(item.get("zh_name") or "").strip() for item in candidates if str(item.get("zh_name") or "").strip()}
    if len(zh_names) != 1:
        return None

    for domain_name in owner_domains or []:
        domain_candidates = [item for item in candidates if item.get("domain") == domain_name]
        if len(domain_candidates) == 1:
            return domain_candidates[0]
        if len({_normalize_signature(item) for item in domain_candidates}) == 1 and domain_candidates:
            return domain_candidates[0]

    core_candidates = [item for item in candidates if bool(item.get("is_core", False))]
    if len(core_candidates) == 1:
        return core_candidates[0]

    return None


def _resolve_field_for_model(project_context: dict, model_name: str, canonical_name: str) -> tuple[dict | None, str | None]:
    fields = project_context.get("fields") or []
    model_domain_map = project_context.get("model_domain_map") or {}
    owner_domains = model_domain_map.get(model_name) or []

    def _coalesce(candidates: list[dict], reason_prefix: str) -> tuple[dict | None, str | None]:
        if not candidates:
            return None, f"{reason_prefix}未找到映射"
        signatures = {_normalize_signature(item) for item in candidates}
        if len(signatures) > 1:
            preferred = _pick_preferred_conflict_candidate(candidates, owner_domains)
            if preferred:
                return preferred, None
            return None, f"{reason_prefix}存在冲突映射"
        return candidates[0], None

    if owner_domains:
        owner_candidates = [
            item for item in fields
            if item.get("domain") in owner_domains
            and str(item.get("canonical_name") or "").strip() == canonical_name
        ]
        field_item, reason = _coalesce(owner_candidates, f"owner domains {owner_domains} 内")
        if field_item or reason != f"owner domains {owner_domains} 内未找到映射":
            return field_item, reason

    global_candidates = [
        item for item in fields
        if str(item.get("canonical_name") or "").strip() == canonical_name
    ]
    return _coalesce(global_candidates, "全局 canonical_name ")


def sync_dbt_docs(project_context: dict) -> dict:
    """仅为已有模型中 description 为空的列补建议值"""
    project_root = Path(project_context["project_root"])
    model_dir = project_root / "dbt_project" / "models"
    updated_files = []
    updated_columns = []
    skipped_columns = []
    warnings = []

    for path in sorted(model_dir.rglob("*.yml")):
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        models = payload.get("models") or []
        changed = False

        for model in models:
            model_name = model.get("name")
            for column in model.get("columns") or []:
                column_name = str(column.get("name") or "").strip()
                if not model_name or not column_name:
                    continue
                if str(column.get("description") or "").strip():
                    continue

                field_item, reason = _resolve_field_for_model(project_context, model_name, column_name)
                if not field_item:
                    skipped_columns.append(
                        {
                            "file": str(path),
                            "model": model_name,
                            "column": column_name,
                            "reason": reason,
                        }
                    )
                    warnings.append(f"{model_name}.{column_name} 跳过：{reason}")
                    continue

                column["description"] = format_bilingual_description(field_item)
                changed = True
                updated_columns.append(
                    {
                        "file": str(path),
                        "model": model_name,
                        "column": column_name,
                        "description": column["description"],
                    }
                )

        if changed:
            path.write_text(
                yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            updated_files.append(str(path))

    passed = len(updated_files) > 0 or len(skipped_columns) >= 0
    return {
        "passed": passed,
        "updated_files": updated_files,
        "updated_columns": updated_columns,
        "updated_count": len(updated_columns),
        "skipped_columns": skipped_columns,
        "warnings": sorted(set(warnings)),
    }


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


def _build_analysis_model_name(mart_model: str) -> str:
    suffix = mart_model[5:] if mart_model.startswith("mart_") else mart_model
    return f"analysis_zh_{suffix}"


def _render_analysis_view_sql(mart_model: str, actual_columns: list[str], mapping: dict[str, str]) -> str:
    select_lines = []
    for column_name in actual_columns:
        alias = mapping[column_name].replace('"', '\\"')
        select_lines.append(f'    {column_name} AS "{alias}"')

    body = ",\n".join(select_lines)
    return (
        "{{ config(materialized='view', schema='analysis_zh') }}\n\n"
        f"-- {_build_analysis_model_name(mart_model)}: {mart_model} 中文便利视图\n"
        "SELECT\n"
        f"{body}\n"
        f"FROM {{{{ ref('{mart_model}') }}}}\n"
    )


def refresh_analysis_views(project_context: dict, force: bool = False, skip_dbt_build: bool = False) -> dict:
    """生成并刷新核心 mart 的中文分析视图"""
    validation_result = validate(project_context)
    if validation_result["blocking_errors"]:
        return {
            "passed": False,
            "blocking_errors": list(validation_result["blocking_errors"]),
            "warnings": list(validation_result["warnings"]),
            "generated_models": [],
            "generated_files": [],
            "skipped_existing": [],
            "dbt_build": None,
        }

    core_marts = []
    model_domain_map = project_context.get("model_domain_map") or {}
    for domain_item in project_context.get("domains") or []:
        if not domain_item.get("is_core"):
            continue
        for mart_model in domain_item.get("mart_models") or []:
            if mart_model:
                core_marts.append(mart_model)
    core_marts = sorted(dict.fromkeys(core_marts))

    if not core_marts:
        return {
            "passed": True,
            "blocking_errors": [],
            "warnings": ["当前没有已注册的核心 mart，可跳过中文分析视图生成"],
            "generated_models": [],
            "generated_files": [],
            "skipped_existing": [],
            "dbt_build": None,
        }

    project_root = Path(project_context["project_root"])
    analysis_dir = project_root / "dbt_project" / "models" / "analysis_zh"
    analysis_dir.mkdir(parents=True, exist_ok=True)

    dbt_build = None
    if not skip_dbt_build and core_marts:
        select_args = [f"+{mart_model}" for mart_model in core_marts]
        dbt_build = run_dbt_command(["build", "--select", *select_args], timeout=600)
        if not dbt_build["success"]:
            return {
                "passed": False,
                "blocking_errors": ["dbt build 核心 mart 失败，无法生成中文分析视图"],
                "warnings": [],
                "generated_models": [],
                "generated_files": [],
                "skipped_existing": [],
                "dbt_build": dbt_build,
            }

    runtime_config = project_context.get("runtime_config")
    conn = get_connection(read_only=True, runtime_config=runtime_config)
    blocking_errors = []
    warnings = []
    generated_models = []
    generated_files = []
    skipped_existing = []

    try:
        for mart_model in core_marts:
            owner_domains = model_domain_map.get(mart_model) or []
            actual_columns = _load_actual_columns(conn, "marts", mart_model)
            if not actual_columns:
                blocking_errors.append(f"marts.{mart_model} 不存在或无字段，无法生成中文分析视图")
                continue

            mapping = {}
            for column_name in actual_columns:
                field_item, reason = _resolve_field_for_model(project_context, mart_model, column_name)
                if not field_item:
                    blocking_errors.append(
                        f"核心 mart '{mart_model}' 列 '{column_name}' 缺少中文映射: {reason}"
                    )
                    continue
                mapping[column_name] = format_bilingual_name(column_name, field_item.get("zh_name"))

            if len(mapping) != len(actual_columns):
                continue

            analysis_model = _build_analysis_model_name(mart_model)
            sql_path = analysis_dir / f"{analysis_model}.sql"
            sql_content = _render_analysis_view_sql(mart_model, actual_columns, mapping)

            if sql_path.exists() and sql_path.read_text(encoding="utf-8") != sql_content and not force:
                skipped_existing.append(str(sql_path))
                warnings.append(f"{sql_path} 已存在且内容不同，未覆盖")
            else:
                sql_path.write_text(sql_content, encoding="utf-8")
                generated_files.append(str(sql_path))

            generated_models.append(
                {
                    "mart_model": mart_model,
                    "analysis_model": analysis_model,
                    "owner_domains": owner_domains,
                    "column_count": len(actual_columns),
                    "file": str(sql_path),
                }
            )
    finally:
        conn.close()

    if blocking_errors:
        return {
            "passed": False,
            "blocking_errors": blocking_errors,
            "warnings": warnings,
            "generated_models": generated_models,
            "generated_files": generated_files,
            "skipped_existing": skipped_existing,
            "dbt_build": None,
        }

    if not skip_dbt_build and generated_models:
        analysis_select_args = [item["analysis_model"] for item in generated_models]
        dbt_build = run_dbt_command(["build", "--select", *analysis_select_args], timeout=600)
        if not dbt_build["success"]:
            return {
                "passed": False,
                "blocking_errors": ["dbt build 中文分析视图失败"],
                "warnings": warnings,
                "generated_models": generated_models,
                "generated_files": generated_files,
                "skipped_existing": skipped_existing,
                "dbt_build": dbt_build,
            }

    return {
        "passed": True,
        "blocking_errors": [],
        "warnings": warnings,
        "generated_models": generated_models,
        "generated_files": generated_files,
        "skipped_existing": skipped_existing,
        "dbt_build": dbt_build,
    }


def _filter_domains(project_context: dict, domain: str | None, core_only: bool) -> list[dict]:
    rows = list(project_context.get("domains") or [])
    if domain:
        rows = [item for item in rows if item.get("domain") == domain]
    if core_only:
        rows = [item for item in rows if item.get("is_core")]
    return rows


def export_metadata_assets(project_context: dict, domain: str | None = None, core_only: bool = False) -> dict:
    """导出字段字典、domain 清单、覆盖率与核心对象说明书"""
    validation_result = validate(project_context)
    coverage_rows = validation_result.get("coverage_summary", {}).get("domains", []) or []
    coverage_map = {item["domain"]: item for item in coverage_rows}

    selected_domains = _filter_domains(project_context, domain, core_only)
    selected_domain_names = {item.get("domain") for item in selected_domains}
    selected_fields = [
        item for item in (project_context.get("fields") or [])
        if item.get("domain") in selected_domain_names
    ]
    selected_missing_fields = [
        item for item in (validation_result.get("missing_fields") or [])
        if item.get("domain") in selected_domain_names
    ]
    selected_priority_items = [
        item for item in (validation_result.get("priority_items") or [])
        if item.get("domain") in selected_domain_names
    ]

    output_dir = Path(project_context["generated_metadata_dir"]) / "exports"
    handbook_dir = output_dir / "core_domain_handbooks"
    output_dir.mkdir(parents=True, exist_ok=True)
    handbook_dir.mkdir(parents=True, exist_ok=True)

    files = []
    delivery_rows = []

    def _register_file(path: Path, category: str, description: str, audience: str, recommended_order: int):
        files.append(str(path))
        delivery_rows.append(
            {
                "order": recommended_order,
                "file_name": path.name,
                "relative_path": str(path.relative_to(output_dir)),
                "category": category,
                "audience": audience,
                "description": description,
            }
        )

    field_rows = []
    for item in selected_fields:
        field_rows.append(
            {
                "domain": item.get("domain"),
                "source_name": item.get("source_name"),
                "stg_model": item.get("stg_model"),
                "mart_models": ", ".join(item.get("mart_models") or []),
                "raw_name": item.get("raw_name"),
                "canonical_name": item.get("canonical_name"),
                "zh_name": item.get("zh_name"),
                "bilingual_name": format_bilingual_name(item.get("canonical_name"), item.get("zh_name")),
                "description": item.get("description"),
                "required_level": item.get("required_level"),
                "is_core": bool(item.get("is_core", False)),
            }
        )

    domain_rows = []
    for item in selected_domains:
        coverage_item = coverage_map.get(item.get("domain"), {})
        domain_rows.append(
            {
                "domain": item.get("domain"),
                "source_name": item.get("source_name"),
                "stg_model": item.get("stg_model"),
                "mart_models": ", ".join(item.get("mart_models") or []),
                "is_core": bool(item.get("is_core", False)),
                "field_total": int(coverage_item.get("field_total", 0)),
                "zh_name_coverage_pct": float(coverage_item.get("zh_name_coverage_pct", 0.0)),
                "description_coverage_pct": float(coverage_item.get("description_coverage_pct", 0.0)),
                "full_coverage_pct": float(coverage_item.get("full_coverage_pct", 0.0)),
            }
        )

    coverage_export_rows = [item for item in coverage_rows if item.get("domain") in selected_domain_names]

    def _write_df(df: pd.DataFrame, stem: str):
        csv_path = output_dir / f"{stem}.csv"
        xlsx_path = output_dir / f"{stem}.xlsx"
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        df.to_excel(xlsx_path, index=False, engine="openpyxl")
        category_map = {
            "field_dictionary": ("字段字典", "字段中英文映射主清单", "研发 / BI / 业务"),
            "domain_registry": ("对象注册", "domain/source/stg/mart 注册关系", "研发 / 运维"),
            "coverage_summary": ("覆盖率", "domain 级覆盖率统计摘要", "运维 / 项目负责人"),
            "missing_fields": ("待补字段", "raw 新字段待补清单", "研发 / 运维"),
            "priority_items": ("优先级", "doctor 优先处理对象排序", "运维 / 项目负责人"),
            "delivery_manifest": ("交付索引", "本次导出产物索引与用途说明", "交付接收方"),
        }
        category, description, audience = category_map.get(stem, (stem, stem, "研发"))
        recommended_order = {
            "delivery_manifest": 1,
            "priority_items": 2,
            "coverage_summary": 3,
            "missing_fields": 4,
            "domain_registry": 5,
            "field_dictionary": 6,
        }.get(stem, 9)
        _register_file(csv_path, category, f"{description}（CSV）", audience, recommended_order)
        _register_file(xlsx_path, category, f"{description}（Excel）", audience, recommended_order)

    field_df = pd.DataFrame(field_rows)
    domain_df = pd.DataFrame(domain_rows)
    coverage_df = pd.DataFrame(coverage_export_rows)
    missing_df = pd.DataFrame(selected_missing_fields)
    priority_df = pd.DataFrame(selected_priority_items)

    _write_df(field_df, "field_dictionary")
    _write_df(domain_df, "domain_registry")
    _write_df(coverage_df, "coverage_summary")
    _write_df(missing_df, "missing_fields")
    _write_df(priority_df, "priority_items")

    handbook_files = []
    for domain_item in selected_domains:
        if not domain_item.get("is_core"):
            continue
        domain_name = domain_item.get("domain")
        domain_df_export = field_df[field_df["domain"] == domain_name].copy()
        csv_path = handbook_dir / f"{domain_name}.csv"
        xlsx_path = handbook_dir / f"{domain_name}.xlsx"
        domain_df_export.to_csv(csv_path, index=False, encoding="utf-8-sig")
        overview_df = pd.DataFrame(
            [
                {
                    "domain": domain_name,
                    "source_name": domain_item.get("source_name"),
                    "stg_model": domain_item.get("stg_model"),
                    "mart_models": ", ".join(domain_item.get("mart_models") or []),
                    "is_core": bool(domain_item.get("is_core", False)),
                    "field_total": int(coverage_map.get(domain_name, {}).get("field_total", 0)),
                    "full_coverage_pct": float(coverage_map.get(domain_name, {}).get("full_coverage_pct", 0.0)),
                    "usage_note": "先看 overview，再看 field_dictionary，用于核心对象字段交付说明。",
                }
            ]
        )
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            overview_df.to_excel(writer, sheet_name="overview", index=False)
            domain_df_export.to_excel(writer, sheet_name="field_dictionary", index=False)
        handbook_files.extend([str(csv_path), str(xlsx_path)])
        _register_file(csv_path, "核心对象说明书", f"核心 domain {domain_name} 字段说明书（CSV）", "业务 / BI", 7)
        _register_file(xlsx_path, "核心对象说明书", f"核心 domain {domain_name} 字段说明书（Excel）", "业务 / BI", 7)

    workbook_path = output_dir / "metadata_assets.xlsx"
    usage_notes_df = pd.DataFrame(
        [
            {"section": "建议阅读顺序", "content": "delivery_index -> priority_items -> coverage_summary -> missing_fields -> field_dictionary"},
            {"section": "双语字段格式", "content": "统一使用 中文名(canonical_name)"},
            {"section": "优先处理口径", "content": "P1 优先于 P2/P3；核心 domain 优先于非核心 domain"},
            {"section": "刷新命令", "content": "make metadata-doctor && make metadata-export-assets"},
        ]
    )
    delivery_readme_path = output_dir / "delivery_readme.txt"
    delivery_readme = "\n".join(
        [
            "Metadata 交付说明",
            "",
            "建议阅读顺序：",
            "0. metadata_assets.xlsx（总工作簿入口）",
            "1. delivery_manifest.*",
            "2. priority_items.*",
            "3. coverage_summary.* / missing_fields.*",
            "4. field_dictionary.*",
            "5. core_domain_handbooks/*",
            "",
            f"本次导出 domain 数: {len(domain_rows)}",
            f"本次导出字段数: {len(field_rows)}",
            f"优先处理对象数: {len(selected_priority_items)}",
            "",
            "推荐刷新命令：",
            "make metadata-doctor",
            "make metadata-export-assets",
        ]
    )
    delivery_readme_path.write_text(delivery_readme, encoding="utf-8")
    _register_file(delivery_readme_path, "交付说明", "本次 metadata 交付说明与阅读顺序", "交付接收方", 1)

    _register_file(workbook_path, "总工作簿", "metadata 全量交付工作簿，含索引页与使用说明", "交付接收方", 1)
    delivery_manifest_df = pd.DataFrame(sorted(delivery_rows, key=lambda item: (item["order"], item["category"], item["file_name"])))
    _write_df(delivery_manifest_df, "delivery_manifest")

    with pd.ExcelWriter(workbook_path, engine="openpyxl") as writer:
        delivery_manifest_df.to_excel(writer, sheet_name="delivery_index", index=False)
        usage_notes_df.to_excel(writer, sheet_name="usage_notes", index=False)
        priority_df.to_excel(writer, sheet_name="priority_items", index=False)
        field_df.to_excel(writer, sheet_name="field_dictionary", index=False)
        domain_df.to_excel(writer, sheet_name="domain_registry", index=False)
        coverage_df.to_excel(writer, sheet_name="coverage_summary", index=False)
        missing_df.to_excel(writer, sheet_name="missing_fields", index=False)
        for domain_item in selected_domains:
            if not domain_item.get("is_core"):
                continue
            domain_name = domain_item.get("domain")
            sheet_name = f"core_{domain_name}"[:31]
            field_df[field_df["domain"] == domain_name].to_excel(writer, sheet_name=sheet_name, index=False)

    return {
        "passed": True,
        "validation_passed": validation_result.get("passed", False),
        "blocking_errors": list(validation_result.get("blocking_errors") or []),
        "warnings": list(validation_result.get("warnings") or []),
        "output_dir": str(output_dir),
        "files": files,
        "field_count": len(field_rows),
        "domain_count": len(domain_rows),
        "core_handbook_count": len(handbook_files) // 2,
        "priority_item_count": len(selected_priority_items),
        "template_file_count": len([item for item in delivery_rows if item["category"] in {"交付说明", "交付索引", "总工作簿"}]),
        "priority_items": selected_priority_items,
    }
