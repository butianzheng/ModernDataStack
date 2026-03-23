"""Precheck - 环境与配置预检查"""
import importlib
import os
import logging
from ops.config_loader import get_conf_dir, get_duckdb_path, get_project_root
from ops.config_validator import validate_all_configs
from ops.dbt_utils import PROFILES_FILE, resolve_dbt_command, run_dbt_debug
from ops.metadata_loader import load_project_context

logger = logging.getLogger("offline_data_platform")

REQUIRED_MODULES = [
    ("duckdb", "duckdb"),
    ("pandas", "pandas"),
    ("openpyxl", "openpyxl"),
    ("PyYAML", "yaml"),
]


def _requires_live_db2_driver(project_context: dict) -> bool:
    sources = project_context.get("sources_config", {}).get("sources", [])
    for source in sources:
        if not source.get("enabled", True):
            continue
        if source.get("source_type") == "db2":
            return True
    return False


def _check_python_dependencies(include_ibm_db: bool = False):
    required_modules = list(REQUIRED_MODULES)
    if include_ibm_db:
        required_modules.append(("ibm_db", "ibm_db"))

    missing = []
    for label, module_name in required_modules:
        try:
            importlib.import_module(module_name)
        except ImportError:
            missing.append(label)
    return missing


def _dbt_debug_is_soft_pass(debug_result: dict) -> bool:
    if debug_result.get("success"):
        return False
    output = debug_result.get("output", "")
    return "Connection test: [OK connection ok]" in output and "git" in output and "[ERROR]" in output


def run_healthcheck() -> dict:
    """执行预检查，返回 {passed: bool, checks: [...]}"""
    project_context = load_project_context()
    project_root = get_project_root()
    conf_dir = get_conf_dir()
    runtime_config = project_context["runtime_config"]
    checks = []
    warnings = []

    # 1. 检查配置文件
    for conf_file in [
        "runtime.yaml",
        "sources.yaml",
        "export.yaml",
        "quality_rules.yaml",
        "domain_registry.yaml",
        "field_dictionary.yaml",
    ]:
        path = os.path.join(conf_dir, conf_file)
        exists = os.path.isfile(path)
        checks.append({"name": f"conf/{conf_file}", "passed": exists})
        if not exists:
            logger.error(f"配置文件缺失: {path}")

    # 2. 检查 DuckDB 文件
    db_path = get_duckdb_path(runtime_config=runtime_config)
    db_exists = os.path.isfile(db_path)
    checks.append({"name": "DuckDB 文件", "passed": db_exists})
    if not db_exists:
        logger.error(f"DuckDB 文件不存在: {db_path}")

    # 3. 检查 dbt profile 文件
    profile_exists = os.path.isfile(PROFILES_FILE)
    checks.append({"name": "dbt profile 文件", "passed": profile_exists})
    if not profile_exists:
        logger.error(f"dbt profile 缺失: {PROFILES_FILE}")

    # 4. 检查 Python 依赖
    needs_ibm_db = _requires_live_db2_driver(project_context)
    missing_modules = _check_python_dependencies(include_ibm_db=needs_ibm_db)
    deps_ok = len(missing_modules) == 0
    checks.append({"name": "Python 依赖", "passed": deps_ok})
    if not deps_ok:
        logger.error(f"Python 依赖缺失: {', '.join(missing_modules)}")
    elif not needs_ibm_db:
        warnings.append("当前未启用真实 db2 数据源，跳过 ibm_db 强依赖检查")

    # 5. 检查 dbt 命令可用
    dbt_status = resolve_dbt_command()
    dbt_ok = dbt_status["passed"]
    checks.append({"name": "dbt 命令", "passed": dbt_ok})
    if not dbt_ok:
        logger.error(f"dbt 命令不可用: {dbt_status['error']}")

    # 6. 检查 dbt profile 是否可用
    dbt_debug_ok = False
    if dbt_ok and profile_exists:
        debug_result = run_dbt_debug(timeout=60)
        dbt_debug_ok = debug_result["success"]
        if not dbt_debug_ok and _dbt_debug_is_soft_pass(debug_result):
            dbt_debug_ok = True
            warnings.append("dbt debug 检测到 git 缺失，但 DuckDB 连接正常，降级为 warning")
            logger.warning(f"dbt debug 降级为 warning: {debug_result['output'].strip()}")
        elif not dbt_debug_ok:
            logger.error(f"dbt debug 失败: {debug_result['output'].strip()}")
    else:
        logger.error("dbt debug 跳过：dbt 命令或 profile 文件不可用")
    checks.append({"name": "dbt profile 可用性", "passed": dbt_debug_ok})

    # 7. 检查日志目录
    log_dir = os.path.join(project_root, runtime_config["paths"]["log_dir"])
    os.makedirs(os.path.join(log_dir, "app"), exist_ok=True)
    os.makedirs(os.path.join(log_dir, "batch"), exist_ok=True)
    checks.append({"name": "日志目录", "passed": True})

    # 8. 检查导出目录
    export_dir = os.path.join(project_root, runtime_config["paths"]["export_dir"])
    for sub in ["csv", "excel", "archive"]:
        os.makedirs(os.path.join(export_dir, sub), exist_ok=True)
    checks.append({"name": "导出目录", "passed": True})

    # 9. 配置内容校验
    validation = validate_all_configs()
    checks.append({"name": "配置校验", "passed": validation["passed"]})
    if not validation["passed"]:
        for err in validation["errors"]:
            logger.error(f"  {err}")

    passed = all(c["passed"] for c in checks)
    return {"passed": passed, "checks": checks, "warnings": warnings}
