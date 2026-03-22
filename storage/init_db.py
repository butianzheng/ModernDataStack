"""DuckDB 数据库初始化脚本"""
import os
import sys

import duckdb

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ops.config_loader import get_duckdb_path, get_project_root


def init_db():
    project_root = get_project_root()
    db_path = get_duckdb_path()
    bootstrap_path = f"{project_root}/storage/bootstrap.sql"

    # 确保目录存在
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    # 读取 bootstrap SQL
    with open(bootstrap_path, "r", encoding="utf-8") as f:
        sql = f.read()

    # 执行初始化
    conn = duckdb.connect(db_path)
    try:
        for statement in sql.split(";"):
            statement = statement.strip()
            if statement:
                conn.execute(statement)
        print(f"数据库初始化完成: {db_path}")

        # 验证
        schemas = conn.execute("SELECT schema_name FROM information_schema.schemata").fetchall()
        schema_names = [s[0] for s in schemas]
        for s in ["raw", "marts", "ops"]:
            assert s in schema_names, f"Schema '{s}' 未创建"
        print(f"Schema 验证通过: {schema_names}")

        tables = conn.execute(
            "SELECT table_schema, table_name FROM information_schema.tables "
            "WHERE table_schema = 'ops'"
        ).fetchall()
        print(f"Ops 表: {[f'{t[0]}.{t[1]}' for t in tables]}")
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
