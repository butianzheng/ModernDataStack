"""统一日志配置"""
import os
import logging
from ops.metadata_loader import load_project_context


def setup_logger(name="offline_data_platform", level=logging.INFO, runtime_config=None, project_root=None):
    """配置并返回 logger"""
    if runtime_config is None or project_root is None:
        project_context = load_project_context()
        runtime_config = runtime_config or project_context["runtime_config"]
        project_root = project_root or project_context["project_root"]

    log_dir = os.path.join(project_root, runtime_config["paths"]["log_dir"], "app")
    os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 控制台输出
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    # 文件输出
    file_handler = logging.FileHandler(
        os.path.join(log_dir, "app.log"), encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
