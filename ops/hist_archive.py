"""历史归档 - 将 marts 表快照写入 hist schema"""
import logging
from datetime import datetime

logger = logging.getLogger("offline_data_platform")

HIST_TABLES = {
    "mart_contract_tracking": "hist_contract_tracking",
    "mart_process_summary": "hist_process_summary",
}


def ensure_hist_tables(conn):
    """确保 hist 表存在，首次运行时从 marts 表结构自动创建"""
    for mart_table, hist_table in HIST_TABLES.items():
        exists = conn.execute(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_schema = 'hist' AND table_name = ?",
            [hist_table]
        ).fetchone()[0]

        if not exists:
            conn.execute(
                f"CREATE TABLE hist.{hist_table} AS "
                f"SELECT *, CAST(NULL AS VARCHAR) AS _batch_id, "
                f"CAST(NULL AS TIMESTAMP) AS _snapshot_at "
                f"FROM marts.{mart_table} WHERE 1=0"
            )
            logger.info(f"创建历史表: hist.{hist_table}")


def archive_marts(conn, batch_id):
    """将当前 marts 表数据快照到 hist schema"""
    ensure_hist_tables(conn)
    snapshot_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    results = []

    for mart_table, hist_table in HIST_TABLES.items():
        # 获取 marts 表的列（排除 hist 专有列）
        cols = conn.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'marts' AND table_name = ?",
            [mart_table]
        ).fetchall()
        col_names = [c[0] for c in cols]
        col_list = ", ".join(f'"{c}"' for c in col_names)

        conn.execute(
            f"INSERT INTO hist.{hist_table} ({col_list}, _batch_id, _snapshot_at) "
            f"SELECT {col_list}, '{batch_id}', TIMESTAMP '{snapshot_at}' "
            f"FROM marts.{mart_table}"
        )

        row_count = conn.execute(
            f"SELECT COUNT(*) FROM marts.{mart_table}"
        ).fetchone()[0]

        results.append({
            "mart_table": mart_table,
            "hist_table": hist_table,
            "rows": row_count
        })
        logger.info(f"归档: marts.{mart_table} -> hist.{hist_table} ({row_count} 行, batch={batch_id})")

    return results
