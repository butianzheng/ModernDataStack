"""Pipeline 主控 - 7 步编排"""
import sys
import os
import argparse
import logging
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ops.db_connector import get_connection
from ops.logger_setup import setup_logger
from ops.metadata_loader import load_project_context
from ops.healthcheck import run_healthcheck
from ops.run_ingestion import run_ingestion
from ops.run_dbt import run_dbt_build, run_dbt_test
from ops.run_quality import run_quality
from ops.run_export import run_export
from ops.reconciliation import run_reconciliation
from ops.hist_archive import archive_marts

logger = setup_logger()


def _update_batch(conn, batch_id, job_name, status, summary=None):
    if status == "started":
        conn.execute(
            "INSERT INTO ops.ops_batch (batch_id, job_name, started_at, status) "
            "VALUES (?, ?, current_timestamp, ?)",
            [batch_id, job_name, status]
        )
    else:
        conn.execute(
            "UPDATE ops.ops_batch SET ended_at = current_timestamp, status = ?, summary = ? "
            "WHERE batch_id = ?",
            [status, summary, batch_id]
        )


def run_pipeline(job="daily", skip_export=False, skip_quality=False):
    """执行完整 pipeline"""
    batch_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    project_context = load_project_context()
    config = project_context["runtime_config"]
    stop_on_dbt_fail = config["pipeline"].get("stop_on_dbt_test_fail", True)
    stop_on_quality_fail = config["pipeline"].get("stop_on_quality_fail", False)

    conn = get_connection(runtime_config=config)
    _update_batch(conn, batch_id, job, "started")
    conn.close()

    logger.info(f"{'='*60}")
    logger.info(f"Pipeline 开始: batch={batch_id}, job={job}")
    logger.info(f"{'='*60}")

    step_results = {}
    failed = False

    # Step1: Precheck
    logger.info("[Step1] Precheck 开始")
    result = run_healthcheck()
    step_results["precheck"] = result
    for c in result["checks"]:
        status_str = "PASS" if c["passed"] else "FAIL"
        logger.info(f"  {c['name']}: {status_str}")
    if not result["passed"]:
        logger.error("[Step1] Precheck 失败，终止 pipeline")
        failed = True

    # Step2: Ingestion
    if not failed:
        result = run_ingestion(batch_id)
        step_results["ingestion"] = result
        if not result["passed"]:
            logger.warning("[Step2] 部分 Ingestion 失败")
            # ingestion 部分失败不终止

    # Step3: dbt build
    if not failed:
        result = run_dbt_build()
        step_results["dbt_build"] = result
        if not result["passed"]:
            logger.error("[Step3] dbt build 失败，跳过后续步骤")
            failed = True

    # Step4: dbt test
    if not failed:
        result = run_dbt_test()
        step_results["dbt_test"] = result
        if not result["passed"] and stop_on_dbt_fail:
            logger.error("[Step4] dbt test 失败，终止 pipeline")
            failed = True

    # Step5: Quality Check
    if not failed and not skip_quality:
        result = run_quality(batch_id)
        step_results["quality"] = result
        if not result["passed"] and stop_on_quality_fail:
            logger.error("[Step5] Quality 失败，终止 pipeline")
            failed = True

    # Step5.5: Reconciliation（对账）
    if not failed and not skip_quality:
        result = run_reconciliation(batch_id)
        step_results["reconciliation"] = result
        if not result["passed"]:
            logger.warning("[Reconciliation] 对账存在差异")

    # Step5.6: Hist Archive（历史归档）
    if not failed:
        try:
            logger.info(f"[Hist] 历史归档开始 (batch={batch_id})")
            conn = get_connection(runtime_config=config)
            archive_results = archive_marts(conn, batch_id)
            conn.close()
            step_results["hist_archive"] = {"passed": True, "results": archive_results}
        except Exception as e:
            logger.warning(f"[Hist] 历史归档失败: {e}")
            step_results["hist_archive"] = {"passed": False, "error": str(e)}

    # Step6: Export
    if not failed and not skip_export:
        result = run_export(batch_id, project_context=project_context)
        step_results["export"] = result
        if not result["passed"]:
            logger.warning("[Step6] 部分 Export 失败")

    # Step7: Summary
    logger.info(f"\n{'='*60}")
    logger.info("Pipeline 执行摘要")
    logger.info(f"{'='*60}")

    final_status = "failed" if failed else "completed"
    summary_lines = []

    for step_name, result in step_results.items():
        passed = result.get("passed", False)
        status_str = "PASS" if passed else "FAIL"
        logger.info(f"  {step_name}: {status_str}")
        summary_lines.append(f"{step_name}={status_str}")

    summary_text = ", ".join(summary_lines)
    logger.info(f"\n  最终状态: {final_status}")
    logger.info(f"  Batch ID: {batch_id}")

    # 更新 batch 状态
    conn = get_connection(runtime_config=config)
    _update_batch(conn, batch_id, job, final_status, summary_text)
    conn.close()

    # 写入 batch 日志文件
    log_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "logs", "batch"
    )
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"batch_{batch_id}.log")
    with open(log_file, "w", encoding="utf-8") as f:
        f.write(f"batch_id: {batch_id}\n")
        f.write(f"job: {job}\n")
        f.write(f"status: {final_status}\n")
        f.write(f"summary: {summary_text}\n")

    logger.info(f"{'='*60}")
    return {"batch_id": batch_id, "status": final_status, "steps": step_results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="离线数据平台 Pipeline")
    parser.add_argument("--job", default="daily", help="任务名称")
    parser.add_argument("--skip-export", action="store_true", help="跳过导出")
    parser.add_argument("--skip-quality", action="store_true", help="跳过质量检查")
    args = parser.parse_args()

    result = run_pipeline(
        job=args.job,
        skip_export=args.skip_export,
        skip_quality=args.skip_quality,
    )
    sys.exit(0 if result["status"] == "completed" else 1)
