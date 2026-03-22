"""Export - 数据导出与归档"""
import argparse
import json
import os
import shutil
import sys
import logging
import pandas as pd
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ops.db_connector import get_connection
from ops.metadata_loader import load_project_context

logger = logging.getLogger("offline_data_platform")
VALID_HEADER_MODES = {"en", "zh", "en_zh"}


def _log_export(conn, batch_id, export_name, source_model, output_file,
                row_count, status, error_msg=None):
    conn.execute(
        "INSERT INTO ops.ops_export_log "
        "(batch_id, export_name, source_model, output_file, row_count, status, error_message) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [batch_id, export_name, source_model, output_file, row_count, status, error_msg]
    )


def _meta_table_exists(conn) -> bool:
    row = conn.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_schema = 'meta' AND table_name = 'meta_field_dictionary'
        """
    ).fetchone()
    return bool(row and row[0])


def _load_header_mapping(conn):
    warnings = []
    if not _meta_table_exists(conn):
        return {}, ["meta.meta_field_dictionary 不存在，保留英文列头"]

    rows = conn.execute(
        """
        SELECT canonical_name, zh_name, domain, is_core
        FROM meta.meta_field_dictionary
        WHERE zh_name IS NOT NULL AND TRIM(zh_name) <> ''
        ORDER BY is_core DESC, domain ASC, canonical_name ASC
        """
    ).fetchall()

    mapping = {}
    for canonical_name, zh_name, domain, _ in rows:
        if canonical_name not in mapping:
            mapping[canonical_name] = zh_name
        elif mapping[canonical_name] != zh_name:
            warnings.append(
                f"列 '{canonical_name}' 存在多份中文映射，已优先采用 domain '{domain}' 之前的定义"
            )

    return mapping, warnings


def _apply_header_mode(df, header_mode, header_mapping):
    warnings = []
    rename_map = {}

    for column in df.columns:
        zh_name = header_mapping.get(column)
        if not zh_name:
            warnings.append(f"列 '{column}' 未找到元数据映射，保留英文列头")
            continue

        if header_mode == "zh":
            rename_map[column] = zh_name
        elif header_mode == "en_zh":
            rename_map[column] = f"{zh_name}({column})"

    return df.rename(columns=rename_map), warnings


def run_export(batch_id: str, project_context: dict | None = None) -> dict:
    """执行数据导出"""
    logger.info(f"[Step6] Export 开始 (batch={batch_id})")
    project_context = project_context or load_project_context()
    export_config = project_context["export_config"]
    project_root = project_context["project_root"]
    conn = get_connection(runtime_config=project_context["runtime_config"])
    run_date = datetime.now().strftime("%Y%m%d")
    results = []

    for exp in export_config["exports"]:
        if not exp.get("enabled", True):
            continue

        export_name = exp["name"]
        source_model = exp["source_model"]
        source_schema = exp.get("source_schema", "marts")
        fmt = exp["format"]
        header_mode = exp.get("header_mode", "en")
        output_path = os.path.join(project_root, exp["output_path"])
        file_name = exp["file_name_pattern"].replace("{run_date}", run_date)
        full_path = os.path.join(output_path, file_name)

        try:
            if header_mode not in VALID_HEADER_MODES:
                raise ValueError(f"不支持的列头模式: {header_mode}")

            os.makedirs(output_path, exist_ok=True)

            # 从 DuckDB 读取数据
            df = conn.execute(f"SELECT * FROM {source_schema}.{source_model}").fetchdf()
            export_warnings = []

            if header_mode != "en":
                header_mapping, mapping_warnings = _load_header_mapping(conn)
                export_warnings.extend(mapping_warnings)
                df, header_warnings = _apply_header_mode(df, header_mode, header_mapping)
                export_warnings.extend(header_warnings)

            row_count = len(df)

            if fmt == "csv":
                df.to_csv(full_path, index=False, encoding="utf-8-sig")
            elif fmt == "excel":
                df.to_excel(full_path, index=False, engine="openpyxl")
            else:
                raise ValueError(f"不支持的导出格式: {fmt}")

            _log_export(conn, batch_id, export_name, source_model,
                        full_path, row_count, "success")
            results.append({"name": export_name, "status": "success",
                            "file": full_path, "rows": row_count, "warnings": export_warnings})
            logger.info(f"  导出完成: {export_name} -> {file_name} ({row_count} 行)")
            for warning in export_warnings:
                logger.warning(f"  导出提示: {export_name} - {warning}")

        except Exception as e:
            error_msg = str(e)
            _log_export(conn, batch_id, export_name, source_model,
                        full_path, 0, "failed", error_msg)
            results.append({"name": export_name, "status": "failed", "error": error_msg})
            logger.error(f"  导出失败: {export_name} - {error_msg}")

    conn.close()

    # 归档导出文件
    archive_results = _archive_exports(results, project_root, run_date)

    fail_count = sum(1 for r in results if r["status"] == "failed")
    return {
        "passed": fail_count == 0,
        "results": results,
        "fail_count": fail_count,
        "archived": archive_results,
    }


def _archive_exports(results, project_root, run_date):
    """将成功导出的文件归档到 exports/archive/{run_date}/"""
    archive_dir = os.path.join(project_root, "exports", "archive", run_date)
    archived = []

    for r in results:
        if r["status"] != "success":
            continue
        src_file = r["file"]
        if not os.path.isfile(src_file):
            continue

        os.makedirs(archive_dir, exist_ok=True)
        dst_file = os.path.join(archive_dir, os.path.basename(src_file))
        shutil.copy2(src_file, dst_file)
        archived.append(dst_file)
        logger.info(f"  归档: {os.path.basename(src_file)} -> archive/{run_date}/")

    return archived


def main():
    parser = argparse.ArgumentParser(description="离线数据平台导出任务")
    parser.add_argument("--batch-id", help="指定 batch_id，不传则自动生成")
    parser.add_argument("--json", action="store_true", help="输出 JSON 摘要")
    args = parser.parse_args()

    batch_id = args.batch_id or datetime.now().strftime("%Y%m%d_%H%M%S")
    result = run_export(batch_id)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    else:
        print("\n=== Export Summary ===")
        print(f"batch_id: {batch_id}")
        print(f"passed: {result['passed']}")
        print(f"fail_count: {result['fail_count']}")
        for item in result["results"]:
            if item["status"] == "success":
                print(f"  {item['name']}: success ({item['rows']} 行)")
            else:
                print(f"  {item['name']}: failed ({item['error']})")

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
