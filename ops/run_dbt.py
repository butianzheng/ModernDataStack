"""dbt 封装 - 供 pipeline 调用"""
import logging
from ops.dbt_utils import has_dbt_packages, run_dbt_command, validate_dbt_docs_artifacts

logger = logging.getLogger("offline_data_platform")

def _run_dbt_command(cmd: list, timeout: int = 300) -> dict:
    """执行 dbt 命令，返回结果"""
    result = run_dbt_command(cmd, timeout=timeout)
    if result["command"]:
        logger.info(f"执行: {' '.join(result['command'])}")
    else:
        logger.error(f"dbt 命令不可用: {result['output']}")
    return result


def run_dbt_deps() -> dict:
    """执行 dbt deps（若无 packages.yml 则跳过）"""
    logger.info("[Step3] dbt deps 开始")
    if not has_dbt_packages():
        message = "未发现 packages.yml，跳过 dbt deps"
        logger.info(f"[Step3] {message}")
        return {"passed": True, "skipped": True, "stats": {}, "output": message}

    result = _run_dbt_command(["deps"], timeout=300)
    if result["success"]:
        logger.info("[Step3] dbt deps 成功")
    else:
        logger.error("[Step3] dbt deps 失败")
    return {
        "passed": result["success"],
        "skipped": False,
        "stats": result["stats"],
        "output": result["output"],
    }


def run_dbt_build() -> dict:
    """执行 dbt build"""
    deps_result = run_dbt_deps()
    if not deps_result["passed"]:
        return {
            "passed": False,
            "stats": {},
            "output": deps_result["output"],
            "deps": deps_result,
        }

    logger.info("[Step3] dbt build 开始")
    result = _run_dbt_command(["build"], timeout=300)

    if result["success"]:
        logger.info(f"[Step3] dbt build 成功: {result['stats']}")
    else:
        logger.error("[Step3] dbt build 失败")
        # 输出最后几行错误信息
        lines = result["output"].strip().split("\n")
        for line in lines[-10:]:
            logger.error(f"  {line.strip()}")

    return {
        "passed": result["success"],
        "stats": result["stats"],
        "output": result["output"],
        "deps": deps_result,
    }


def run_dbt_test() -> dict:
    """执行 dbt test"""
    logger.info("[Step4] dbt test 开始")
    result = _run_dbt_command(["test"], timeout=300)

    if result["success"]:
        logger.info(f"[Step4] dbt test 成功: {result['stats']}")
    else:
        logger.error("[Step4] dbt test 失败")
        lines = result["output"].strip().split("\n")
        for line in lines[-10:]:
            logger.error(f"  {line.strip()}")

    return {"passed": result["success"], "stats": result["stats"], "output": result["output"]}


def run_dbt_docs() -> dict:
    """生成 dbt docs 产物并校验"""
    deps_result = run_dbt_deps()
    if not deps_result["passed"]:
        return {
            "passed": False,
            "stats": {},
            "output": deps_result["output"],
            "deps": deps_result,
            "artifacts": {},
            "missing_artifacts": [],
        }

    logger.info("[Docs] dbt docs generate 开始")
    result = _run_dbt_command(["docs", "generate"], timeout=300)
    artifact_status = validate_dbt_docs_artifacts()

    if result["success"] and artifact_status["passed"]:
        logger.info("[Docs] dbt docs 产物生成成功")
    else:
        logger.error("[Docs] dbt docs 产物生成失败")
        if artifact_status["missing_artifacts"]:
            logger.error(f"[Docs] 缺失产物: {', '.join(artifact_status['missing_artifacts'])}")

    return {
        "passed": result["success"] and artifact_status["passed"],
        "stats": result["stats"],
        "output": result["output"],
        "deps": deps_result,
        "artifacts": artifact_status["artifacts"],
        "missing_artifacts": artifact_status["missing_artifacts"],
    }
