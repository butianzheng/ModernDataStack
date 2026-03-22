"""配置加载器 - 读取 YAML 配置文件"""
import os
import yaml

CONF_DIR_ENV = "OFFLINE_MDS_CONF_DIR"
DB2_ENV_MAP = {
    "host": "DB2_HOST",
    "port": "DB2_PORT",
    "database": "DB2_DATABASE",
    "user": "DB2_USER",
    "password": "DB2_PASSWORD",
    "schema": "DB2_SCHEMA",
}


def _get_project_root():
    """获取项目根目录"""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_conf_dir():
    """获取配置目录，支持环境变量覆盖"""
    conf_dir = os.getenv(CONF_DIR_ENV, "").strip()
    if conf_dir:
        if os.path.isabs(conf_dir):
            return conf_dir
        return os.path.join(_get_project_root(), conf_dir)
    return os.path.join(_get_project_root(), "conf")


def _load_yaml(filename, required=True):
    """加载 conf/ 下的 YAML 文件"""
    path = os.path.join(get_conf_dir(), filename)
    if not os.path.isfile(path):
        if required:
            raise FileNotFoundError(f"配置文件不存在: {path}")
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_runtime():
    return _load_yaml("runtime.yaml")


def load_sources():
    return _load_yaml("sources.yaml")


def load_export():
    return _load_yaml("export.yaml")


def load_quality_rules():
    return _load_yaml("quality_rules.yaml")


def load_domain_registry():
    return _load_yaml("domain_registry.yaml")


def load_field_dictionary():
    return _load_yaml("field_dictionary.yaml")


def load_db2_config(required=True):
    config = _load_yaml("db2.yaml", required=False) or {}
    db2_config = dict(config.get("db2") or {})

    for key, env_name in DB2_ENV_MAP.items():
        env_value = os.getenv(env_name, "").strip()
        if not env_value:
            continue
        db2_config[key] = int(env_value) if key == "port" else env_value

    if not db2_config and required:
        conf_path = os.path.join(get_conf_dir(), "db2.yaml")
        raise FileNotFoundError(
            f"DB2 配置缺失: {conf_path}，或设置 DB2_HOST/DB2_PORT/DB2_DATABASE/DB2_USER/DB2_PASSWORD"
        )

    if not db2_config:
        return {}

    return {"db2": db2_config}


def get_project_root():
    return _get_project_root()


def get_duckdb_path(runtime_config=None):
    """获取 DuckDB 文件的绝对路径"""
    config = runtime_config or load_runtime()
    duckdb_file = config["paths"]["duckdb_file"]
    if os.path.isabs(duckdb_file):
        return duckdb_file
    return os.path.join(_get_project_root(), duckdb_file)
