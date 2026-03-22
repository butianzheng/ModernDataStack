"""Ingestion 调度入口 - 遍历 sources.yaml 执行数据接入"""
import sys
import os
import logging
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ops.db_connector import get_connection
from ops.logger_setup import setup_logger
from ops.metadata_loader import load_project_context
from ingestion.base.raw_loader import RawDuckDBLoader
from ingestion.files.csv_loader import CSVSource
from ingestion.files.excel_loader import ExcelSource
from ingestion.db2.db2_mock import DB2MockSource

logger = setup_logger()

SOURCE_REGISTRY = {
    "csv": CSVSource,
    "excel": ExcelSource,
    "db2_mock": DB2MockSource,
}


def _log_ingestion(conn, batch_id, source_name, raw_table, load_mode,
                   rows_extracted, rows_loaded, schema_changed, status, error_msg=None):
    """写入 ops_ingestion_log"""
    conn.execute(
        "INSERT INTO ops.ops_ingestion_log "
        "(batch_id, source_name, raw_table, load_mode, rows_extracted, rows_loaded, "
        "schema_changed_flag, status, error_message) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [batch_id, source_name, raw_table, load_mode,
         rows_extracted, rows_loaded, schema_changed, status, error_msg]
    )


def run_single_source(src_conf, conn, loader, batch_id, db2_config=None):
    """执行单个数据源的 ingestion，返回结果 dict"""
    source_name = src_conf["name"]
    source_type = src_conf["source_type"]
    raw_table = src_conf["raw_table"]
    load_mode = src_conf.get("load_mode", "full_refresh")

    logger.info(f"开始接入: {source_name} (type={source_type}, mode={load_mode})")

    try:
        # 路由到对应的 Source 类
        if source_type == "db2":
            from ingestion.db2.db2_extractor import DB2Source
            source = DB2Source(src_conf, db2_config or {})
        elif source_type in SOURCE_REGISTRY:
            source = SOURCE_REGISTRY[source_type](src_conf)
        else:
            raise ValueError(f"未知数据源类型: {source_type}")

        # 获取增量值（如果是增量模式）
        last_value = None
        if load_mode == "timestamp_incremental":
            inc_key = src_conf.get("incremental_key")
            if inc_key and loader.schema_sync.table_exists("raw", raw_table):
                result = conn.execute(
                    f'SELECT MAX("{inc_key}") FROM raw.{raw_table}'
                ).fetchone()
                if result and result[0]:
                    last_value = str(result[0])
                    logger.info(f"  增量起点: {inc_key} > {last_value}")

        # 抽取
        if hasattr(source, 'extract') and 'last_incremental_value' in source.extract.__code__.co_varnames:
            df = source.extract(last_incremental_value=last_value)
        else:
            df = source.extract()
        rows_extracted = len(df)

        # 在真正执行 schema sync 之前预判变更，避免同步后再比对导致标记失真
        schema_diff = loader.schema_sync.compare_schema("raw", raw_table, df)
        has_changes = bool(schema_diff.get("new_columns") or schema_diff.get("type_changes"))

        # 加载到 raw 表
        mode_map = {
            "full_refresh": "replace",
            "timestamp_incremental": "append",
            "upsert": "upsert",
        }
        mode = mode_map.get(load_mode, "append")
        rows_loaded = loader.load_dataframe(
            df,
            raw_table,
            schema="raw",
            mode=mode,
            primary_key=src_conf.get("primary_key"),
        )

        _log_ingestion(conn, batch_id, source_name, raw_table, load_mode,
                       rows_extracted, rows_loaded, has_changes, "success")

        logger.info(f"接入完成: {source_name} ({rows_loaded} 行)")
        return {"source": source_name, "status": "success", "rows": rows_loaded}

    except Exception as e:
        error_msg = str(e)
        logger.error(f"接入失败: {source_name} - {error_msg}")
        _log_ingestion(conn, batch_id, source_name, raw_table, load_mode,
                       0, 0, False, "failed", error_msg)
        return {"source": source_name, "status": "failed", "error": error_msg}


def run_all_sources(batch_id=None):
    """遍历所有启用的数据源执行 ingestion"""
    if batch_id is None:
        batch_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    project_context = load_project_context()
    sources_config = project_context["sources_config"]
    runtime_config = project_context["runtime_config"]
    db2_config = project_context.get("db2_config") or {}
    conn = get_connection(runtime_config=runtime_config)
    loader = RawDuckDBLoader(conn, runtime_config=runtime_config)

    results = []
    for src_conf in sources_config["sources"]:
        if not src_conf.get("enabled", True):
            logger.info(f"跳过禁用数据源: {src_conf['name']}")
            continue
        results.append(run_single_source(src_conf, conn, loader, batch_id, db2_config=db2_config))

    conn.close()
    return results


def run_source_by_name(source_name, batch_id=None):
    """按名称执行单个数据源的 ingestion"""
    if batch_id is None:
        batch_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    project_context = load_project_context()
    sources_config = project_context["sources_config"]
    src_conf = next((s for s in sources_config["sources"] if s["name"] == source_name), None)
    if not src_conf:
        raise ValueError(f"数据源 '{source_name}' 未在 sources.yaml 中定义")

    conn = get_connection(runtime_config=project_context["runtime_config"])
    loader = RawDuckDBLoader(conn, runtime_config=project_context["runtime_config"])
    result = run_single_source(
        src_conf,
        conn,
        loader,
        batch_id,
        db2_config=project_context.get("db2_config") or {},
    )
    conn.close()
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Ingestion 调度")
    parser.add_argument("--source", type=str, help="指定单个数据源名称")
    args = parser.parse_args()

    if args.source:
        r = run_source_by_name(args.source)
        print(f"\n=== Ingestion 结果 ===")
        print(f"  {r['source']}: {r['status']}" +
              (f" ({r['rows']} 行)" if r['status'] == 'success' else f" ({r['error']})"))
    else:
        results = run_all_sources()
        print("\n=== Ingestion 结果 ===")
        for r in results:
            print(f"  {r['source']}: {r['status']}" +
                  (f" ({r['rows']} 行)" if r['status'] == 'success' else f" ({r['error']})"))
