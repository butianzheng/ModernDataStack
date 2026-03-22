"""DuckDB 连接管理"""
import duckdb
from ops.config_loader import get_duckdb_path


def get_connection(read_only=False, db_path=None, runtime_config=None):
    """获取 DuckDB 连接"""
    resolved_path = db_path or get_duckdb_path(runtime_config=runtime_config)
    return duckdb.connect(resolved_path, read_only=read_only)
