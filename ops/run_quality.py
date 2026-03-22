"""Quality Check - 数据质量检查（支持 YAML 配置规则）"""
import logging
from ops.db_connector import get_connection
from ops.metadata_loader import load_project_context

logger = logging.getLogger("offline_data_platform")


def _log_quality(conn, batch_id, rule_name, target, actual, threshold, status, detail=None):
    conn.execute(
        "INSERT INTO ops.ops_quality_log "
        "(batch_id, rule_name, target_object, actual_value, threshold, status, detail) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [batch_id, rule_name, target, actual, threshold, status, detail]
    )


def _calc_deviation_pct(current, baseline):
    if baseline in (None, 0):
        return 0 if current in (None, 0) else 100
    return abs(current - baseline) / abs(baseline) * 100


def _load_historical_values(conn, rule_name, batch_id, target=None, limit=None):
    sql = (
        "SELECT actual_value FROM ops.ops_quality_log "
        "WHERE rule_name = ? AND batch_id != ? AND actual_value IS NOT NULL"
    )
    params = [rule_name, batch_id]

    if target is not None:
        sql += " AND target_object = ?"
        params.append(target)

    sql += " ORDER BY created_at DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"

    rows = conn.execute(sql, params).fetchall()
    return [float(row[0]) for row in rows]


def _run_row_count_checks(conn, batch_id, rules, results):
    """行数检查：最小行数 + 波动阈值"""
    for rule in rules:
        target = rule["target"]
        schema = rule.get("schema", "marts")
        min_rows = rule.get("min_rows", 1)
        max_deviation_pct = rule.get("max_deviation_pct", 50)
        history_threshold = rule.get("history_mean_max_deviation_pct", max_deviation_pct)
        history_min_samples = rule.get("history_mean_min_samples", 2)
        history_window = rule.get("history_window_batches")

        try:
            cnt = conn.execute(f"SELECT count(*) FROM {schema}.{target}").fetchone()[0]

            # 最小行数检查
            passed = cnt >= min_rows
            status = "pass" if passed else "fail"
            _log_quality(conn, batch_id, "row_count_min", target, cnt, min_rows, status)
            results.append({"rule": "row_count_min", "target": target,
                            "status": status, "value": cnt})
            logger.info(f"  行数检查 {target}: {cnt} 行 (min={min_rows}) -> {status}")

            # 波动检查：与上次 batch 对比
            prev = conn.execute(
                "SELECT actual_value FROM ops.ops_quality_log "
                "WHERE rule_name = 'row_count_min' AND target_object = ? "
                "AND batch_id != ? ORDER BY created_at DESC LIMIT 1",
                [target, batch_id]
            ).fetchone()

            if prev and prev[0] > 0:
                prev_cnt = prev[0]
                deviation = abs(cnt - prev_cnt) / prev_cnt * 100
                passed = deviation <= max_deviation_pct
                status = "pass" if passed else "warning"
                _log_quality(conn, batch_id, "row_count_deviation", target,
                             deviation, max_deviation_pct, status,
                             f"当前={cnt}, 上次={int(prev_cnt)}")
                results.append({"rule": "row_count_deviation", "target": target,
                                "status": status, "deviation": deviation})
                logger.info(f"  波动检查 {target}: {deviation:.1f}% (max={max_deviation_pct}%) -> {status}")

            # 历史均值对比
            history_values = _load_historical_values(
                conn,
                "row_count_min",
                batch_id,
                target=target,
                limit=history_window,
            )
            if len(history_values) >= history_min_samples:
                history_mean = sum(history_values) / len(history_values)
                deviation = _calc_deviation_pct(cnt, history_mean)
                passed = deviation <= history_threshold
                status = "pass" if passed else "warning"
                detail = f"当前={cnt}, 历史均值={history_mean:.2f}, 样本数={len(history_values)}"
                _log_quality(
                    conn,
                    batch_id,
                    "row_count_history_mean",
                    target,
                    deviation,
                    history_threshold,
                    status,
                    detail,
                )
                results.append({
                    "rule": "row_count_history_mean",
                    "target": target,
                    "status": status,
                    "deviation": deviation,
                    "history_mean": history_mean,
                    "samples": len(history_values),
                })
                logger.info(
                    f"  历史均值 {target}: {deviation:.1f}% (max={history_threshold}%) -> {status}"
                )

        except Exception as e:
            _log_quality(conn, batch_id, "row_count_min", target, 0, min_rows, "error", str(e))
            results.append({"rule": "row_count_min", "target": target,
                            "status": "error", "error": str(e)})
            logger.error(f"  行数检查 {target} 失败: {e}")


def _run_metric_checks(conn, batch_id, rules, results):
    """指标波动检查：自定义 SQL 指标与历史对比"""
    for rule in rules:
        name = rule["name"]
        description = rule.get("description", name)
        metric_sql = rule["metric_sql"]
        max_deviation_pct = rule.get("max_deviation_pct", 20)
        history_threshold = rule.get("history_mean_max_deviation_pct", max_deviation_pct)
        history_min_samples = rule.get("history_mean_min_samples", 2)
        history_window = rule.get("history_window_batches")

        try:
            current_val = conn.execute(metric_sql).fetchone()[0]
            current_val = float(current_val) if current_val is not None else 0

            _log_quality(conn, batch_id, f"metric_{name}", description,
                         current_val, 0, "pass", f"当前值={current_val}")

            # 与上次对比
            prev = conn.execute(
                "SELECT actual_value FROM ops.ops_quality_log "
                "WHERE rule_name = ? AND batch_id != ? "
                "ORDER BY created_at DESC LIMIT 1",
                [f"metric_{name}", batch_id]
            ).fetchone()

            if prev and prev[0] != 0:
                prev_val = prev[0]
                deviation = abs(current_val - prev_val) / abs(prev_val) * 100
                passed = deviation <= max_deviation_pct
                status = "pass" if passed else "warning"
                _log_quality(conn, batch_id, f"metric_deviation_{name}", description,
                             deviation, max_deviation_pct, status,
                             f"当前={current_val:.2f}, 上次={prev_val:.2f}")
                results.append({"rule": f"metric_deviation_{name}", "target": description,
                                "status": status, "deviation": deviation})
                logger.info(f"  指标波动 {description}: {deviation:.1f}% (max={max_deviation_pct}%) -> {status}")
            else:
                results.append({"rule": f"metric_{name}", "target": description,
                                "status": "pass", "value": current_val})
                logger.info(f"  指标记录 {description}: {current_val:.2f} (首次，无历史对比)")

            # 与历史均值比较
            history_values = _load_historical_values(
                conn,
                f"metric_{name}",
                batch_id,
                target=description,
                limit=history_window,
            )
            if len(history_values) >= history_min_samples:
                history_mean = sum(history_values) / len(history_values)
                deviation = _calc_deviation_pct(current_val, history_mean)
                passed = deviation <= history_threshold
                status = "pass" if passed else "warning"
                _log_quality(
                    conn,
                    batch_id,
                    f"metric_history_mean_{name}",
                    description,
                    deviation,
                    history_threshold,
                    status,
                    f"当前={current_val:.2f}, 历史均值={history_mean:.2f}, 样本数={len(history_values)}",
                )
                results.append({
                    "rule": f"metric_history_mean_{name}",
                    "target": description,
                    "status": status,
                    "deviation": deviation,
                    "history_mean": history_mean,
                    "samples": len(history_values),
                })
                logger.info(
                    f"  历史均值 {description}: {deviation:.1f}% (max={history_threshold}%) -> {status}"
                )

        except Exception as e:
            results.append({"rule": f"metric_{name}", "target": description,
                            "status": "error", "error": str(e)})
            logger.error(f"  指标检查 {name} 失败: {e}")


def run_quality(batch_id: str) -> dict:
    """执行质量检查"""
    logger.info(f"[Step5] Quality Check 开始 (batch={batch_id})")
    project_context = load_project_context()
    conn = get_connection(runtime_config=project_context["runtime_config"])
    results = []

    config = project_context["quality_rules_config"]
    rules = config.get("quality_rules", {})

    # 行数检查
    row_checks = rules.get("row_count_checks", [])
    if row_checks:
        _run_row_count_checks(conn, batch_id, row_checks, results)

    # 指标波动检查
    metric_checks = rules.get("metric_checks", [])
    if metric_checks:
        _run_metric_checks(conn, batch_id, metric_checks, results)

    conn.close()

    fail_count = sum(1 for r in results if r["status"] == "fail")
    return {
        "passed": fail_count == 0,
        "results": results,
        "fail_count": fail_count,
    }
