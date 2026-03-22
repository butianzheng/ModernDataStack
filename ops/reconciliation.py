"""对账体系 - raw vs mart 数据对账"""
import logging
from ops.db_connector import get_connection

logger = logging.getLogger("offline_data_platform")

# 对账规则定义：source 表 vs target 表
RECONCILIATION_RULES = [
    {
        "name": "orders_row_count",
        "description": "订单行数: raw vs mart",
        "source_sql": "SELECT COUNT(*) FROM raw.raw_db2_orders",
        "target_sql": "SELECT COUNT(DISTINCT order_id) FROM marts.mart_contract_tracking",
        "tolerance_pct": 5,
    },
    {
        "name": "orders_amount_sum",
        "description": "订单金额总和: raw vs mart",
        "source_sql": "SELECT ROUND(SUM(CAST(AMOUNT AS DOUBLE)), 2) FROM raw.raw_db2_orders",
        "target_sql": "SELECT ROUND(SUM(amount), 2) FROM marts.mart_contract_tracking",
        "tolerance_pct": 1,
    },
    {
        "name": "process_row_count",
        "description": "工序行数: raw vs staging",
        "source_sql": "SELECT COUNT(*) FROM raw.raw_db2_process",
        "target_sql": "SELECT COUNT(*) FROM main.stg_process",
        "tolerance_pct": 0,
    },
    {
        "name": "capacity_row_count",
        "description": "产能计划行数: raw vs mart",
        "source_sql": "SELECT COUNT(*) FROM raw.raw_file_capacity",
        "target_sql": "SELECT SUM(plan_count) FROM marts.mart_process_summary",
        "tolerance_pct": 0,
    },
]


def _log_quality(conn, batch_id, rule_name, target, actual, threshold, status, detail=None):
    conn.execute(
        "INSERT INTO ops.ops_quality_log "
        "(batch_id, rule_name, target_object, actual_value, threshold, status, detail) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [batch_id, rule_name, target, actual, threshold, status, detail]
    )


def run_reconciliation(batch_id: str) -> dict:
    """执行对账检查"""
    logger.info(f"[Reconciliation] 对账开始 (batch={batch_id})")
    conn = get_connection()
    results = []

    for rule in RECONCILIATION_RULES:
        rule_name = rule["name"]
        try:
            source_val = conn.execute(rule["source_sql"]).fetchone()[0]
            target_val = conn.execute(rule["target_sql"]).fetchone()[0]

            source_val = float(source_val) if source_val is not None else 0
            target_val = float(target_val) if target_val is not None else 0

            if source_val == 0:
                deviation_pct = 0 if target_val == 0 else 100
            else:
                deviation_pct = abs(source_val - target_val) / source_val * 100

            tolerance = rule["tolerance_pct"]
            passed = deviation_pct <= tolerance
            status = "pass" if passed else "fail"

            detail = f"source={source_val}, target={target_val}, deviation={deviation_pct:.2f}%"
            _log_quality(conn, batch_id, f"recon_{rule_name}", rule["description"],
                         deviation_pct, tolerance, status, detail)

            results.append({
                "rule": rule_name,
                "description": rule["description"],
                "source_val": source_val,
                "target_val": target_val,
                "deviation_pct": round(deviation_pct, 2),
                "tolerance_pct": tolerance,
                "status": status,
            })
            logger.info(f"  {rule['description']}: {detail} -> {status}")

        except Exception as e:
            error_msg = str(e)
            _log_quality(conn, batch_id, f"recon_{rule_name}", rule["description"],
                         0, 0, "error", error_msg)
            results.append({"rule": rule_name, "status": "error", "error": error_msg})
            logger.error(f"  对账失败 {rule_name}: {error_msg}")

    conn.close()

    fail_count = sum(1 for r in results if r["status"] == "fail")
    error_count = sum(1 for r in results if r["status"] == "error")
    return {
        "passed": fail_count == 0 and error_count == 0,
        "results": results,
        "fail_count": fail_count,
        "error_count": error_count,
    }
