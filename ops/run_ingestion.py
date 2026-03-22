"""Ingestion 封装 - 供 pipeline 调用"""
import logging
from ingestion.jobs.run_all_sources import run_all_sources

logger = logging.getLogger("offline_data_platform")


def run_ingestion(batch_id: str) -> dict:
    """执行 ingestion，返回结果摘要"""
    logger.info(f"[Step2] Ingestion 开始 (batch={batch_id})")
    results = run_all_sources(batch_id=batch_id)

    success_count = sum(1 for r in results if r["status"] == "success")
    fail_count = sum(1 for r in results if r["status"] == "failed")
    total_rows = sum(r.get("rows", 0) for r in results if r["status"] == "success")

    summary = {
        "passed": fail_count == 0,
        "success_count": success_count,
        "fail_count": fail_count,
        "total_rows": total_rows,
        "details": results,
    }

    if fail_count > 0:
        logger.warning(f"[Step2] Ingestion 完成: {success_count} 成功, {fail_count} 失败")
    else:
        logger.info(f"[Step2] Ingestion 完成: {success_count} 源, {total_rows} 行")

    return summary
