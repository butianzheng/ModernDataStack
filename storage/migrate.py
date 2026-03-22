"""DuckDB 数据库迁移工具"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ops.config_loader import get_duckdb_path, get_project_root

MIGRATION_PATTERN = re.compile(r"^(?P<version>\d+)_.*\.sql$")


def ensure_schema_version_table(conn: duckdb.DuckDBPyConnection):
    conn.execute("CREATE SCHEMA IF NOT EXISTS ops")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ops.schema_version (
            version     INTEGER PRIMARY KEY,
            name        VARCHAR NOT NULL,
            applied_at  TIMESTAMP NOT NULL DEFAULT current_timestamp
        )
        """
    )
    conn.execute(
        """
        INSERT INTO ops.schema_version (version, name)
        SELECT 0, 'bootstrap'
        WHERE NOT EXISTS (
            SELECT 1 FROM ops.schema_version
        )
        """
    )


def list_migrations(migrations_dir: Path):
    migrations = []
    if not migrations_dir.exists():
        return migrations

    for path in sorted(migrations_dir.iterdir()):
        if not path.is_file():
            continue
        match = MIGRATION_PATTERN.match(path.name)
        if not match:
            continue
        migrations.append((int(match.group("version")), path))
    return migrations


def get_current_version(conn: duckdb.DuckDBPyConnection) -> int:
    row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM ops.schema_version").fetchone()
    return int(row[0] or 0)


def _execute_sql_file(conn: duckdb.DuckDBPyConnection, sql_path: Path):
    sql = sql_path.read_text(encoding="utf-8")
    statements = [statement.strip() for statement in sql.split(";") if statement.strip()]
    for statement in statements:
        conn.execute(statement)


def apply_migrations(db_path=None, migrations_dir=None):
    db_path = Path(db_path or get_duckdb_path())
    migrations_dir = Path(migrations_dir or Path(get_project_root()) / "storage" / "migrations")

    conn = duckdb.connect(str(db_path))
    applied = []
    try:
        ensure_schema_version_table(conn)
        current_version = get_current_version(conn)

        for version, path in list_migrations(migrations_dir):
            if version <= current_version:
                continue

            conn.execute("BEGIN")
            try:
                _execute_sql_file(conn, path)
                conn.execute(
                    "INSERT INTO ops.schema_version (version, name) VALUES (?, ?)",
                    [version, path.name],
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

            applied.append({"version": version, "name": path.name})
            current_version = version

        return {
            "db_path": str(db_path),
            "migrations_dir": str(migrations_dir),
            "current_version": current_version,
            "applied": applied,
        }
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="DuckDB 数据库迁移")
    parser.add_argument("--db-path", help="DuckDB 文件路径，不传则读取 runtime.yaml")
    parser.add_argument("--migrations-dir", help="迁移目录，不传则使用 storage/migrations")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    result = apply_migrations(db_path=args.db_path, migrations_dir=args.migrations_dir)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("=== Migration Summary ===")
        print(f"db_path: {result['db_path']}")
        print(f"current_version: {result['current_version']}")
        if result["applied"]:
            for item in result["applied"]:
                print(f"  applied: v{item['version']:03d} {item['name']}")
        else:
            print("  no pending migrations")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
