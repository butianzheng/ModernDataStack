"""Schema 同步管理"""
import logging
import duckdb
import pandas as pd

logger = logging.getLogger("offline_data_platform")

# pandas dtype -> DuckDB 类型映射
DTYPE_MAP = {
    "int64": "BIGINT",
    "int32": "INTEGER",
    "float64": "DOUBLE",
    "float32": "FLOAT",
    "object": "VARCHAR",
    "bool": "BOOLEAN",
    "datetime64[ns]": "TIMESTAMP",
    "datetime64[us]": "TIMESTAMP",
}


def _pandas_to_duckdb_type(dtype_str: str) -> str:
    return DTYPE_MAP.get(str(dtype_str), "VARCHAR")


TYPE_ALIASES = {
    "INT": "INTEGER",
    "INTEGER": "INTEGER",
    "BIGINT": "BIGINT",
    "HUGEINT": "BIGINT",
    "SMALLINT": "INTEGER",
    "TINYINT": "INTEGER",
    "DOUBLE": "DOUBLE",
    "FLOAT": "DOUBLE",
    "REAL": "DOUBLE",
    "DECIMAL": "DOUBLE",
    "NUMERIC": "DOUBLE",
    "VARCHAR": "VARCHAR",
    "TEXT": "VARCHAR",
    "STRING": "VARCHAR",
    "BOOLEAN": "BOOLEAN",
    "BOOL": "BOOLEAN",
    "TIMESTAMP": "TIMESTAMP",
    "TIMESTAMP WITH TIME ZONE": "TIMESTAMP",
    "DATE": "TIMESTAMP",
}

NUMERIC_TYPES = {"INTEGER", "BIGINT", "DOUBLE"}


class SchemaTypeChangeError(ValueError):
    """Schema 字段类型变化且当前策略不允许时抛出"""


def _normalize_duckdb_type(type_name: str) -> str:
    normalized = str(type_name or "").strip().upper()
    if "(" in normalized:
        normalized = normalized.split("(", 1)[0].strip()
    return TYPE_ALIASES.get(normalized, normalized or "VARCHAR")


def _select_promoted_type(existing_type: str, incoming_type: str) -> str:
    existing = _normalize_duckdb_type(existing_type)
    incoming = _normalize_duckdb_type(incoming_type)

    if existing == incoming:
        return existing
    if "VARCHAR" in (existing, incoming):
        return "VARCHAR"
    if existing == "TIMESTAMP" and incoming == "TIMESTAMP":
        return "TIMESTAMP"
    if existing in NUMERIC_TYPES and incoming in NUMERIC_TYPES:
        if "DOUBLE" in (existing, incoming):
            return "DOUBLE"
        if "BIGINT" in (existing, incoming):
            return "BIGINT"
        return "INTEGER"
    if existing == "BOOLEAN" and incoming == "BOOLEAN":
        return "BOOLEAN"
    if existing == "BOOLEAN" and incoming in NUMERIC_TYPES:
        return "BIGINT"
    if incoming == "BOOLEAN" and existing in NUMERIC_TYPES:
        return "BIGINT"
    return "VARCHAR"


class SchemaSync:
    """Schema 同步：自动建表、自动补列、类型检查"""

    def __init__(self, conn: duckdb.DuckDBPyConnection, type_change_action: str = "promote"):
        self.conn = conn
        self.type_change_action = type_change_action

    def table_exists(self, schema: str, table_name: str) -> bool:
        result = self.conn.execute(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_schema = ? AND table_name = ?",
            [schema, table_name]
        ).fetchone()
        return result[0] > 0

    def ensure_table_exists(self, schema: str, table_name: str, df: pd.DataFrame):
        """表不存在则根据 DataFrame 自动建表"""
        if self.table_exists(schema, table_name):
            return False

        columns = []
        for col in df.columns:
            duckdb_type = _pandas_to_duckdb_type(df[col].dtype)
            columns.append(f'"{col}" {duckdb_type}')
        # 添加元数据列
        columns.append('"_loaded_at" TIMESTAMP DEFAULT current_timestamp')

        ddl = f'CREATE TABLE {schema}.{table_name} ({", ".join(columns)})'
        self.conn.execute(ddl)
        logger.info(f"自动建表: {schema}.{table_name}")
        return True

    def compare_schema(self, schema: str, table_name: str, df: pd.DataFrame) -> dict:
        """比对 DataFrame 与目标表的 schema 差异"""
        existing_cols = self.conn.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = ? AND table_name = ?",
            [schema, table_name]
        ).fetchall()
        existing_map = {row[0]: _normalize_duckdb_type(row[1]) for row in existing_cols}

        new_columns = []
        type_changes = []
        for col in df.columns:
            incoming_type = _normalize_duckdb_type(_pandas_to_duckdb_type(df[col].dtype))
            if col not in existing_map:
                new_columns.append((col, incoming_type))
                continue

            existing_type = existing_map[col]
            if existing_type != incoming_type:
                type_changes.append({
                    "column": col,
                    "existing_type": existing_type,
                    "incoming_type": incoming_type,
                    "target_type": _select_promoted_type(existing_type, incoming_type),
                })

        return {"new_columns": new_columns, "type_changes": type_changes}

    def apply_add_columns(self, schema: str, table_name: str, new_columns: list):
        """自动补列"""
        for col_name, col_type in new_columns:
            ddl = f'ALTER TABLE {schema}.{table_name} ADD COLUMN "{col_name}" {col_type}'
            self.conn.execute(ddl)
            logger.info(f"自动补列: {schema}.{table_name}.{col_name} ({col_type})")

    def check_type_change(self, changes: list) -> bool:
        """有类型冲突返回 True"""
        if changes:
            for change in changes:
                logger.warning(
                    "类型冲突: %s.%s %s -> %s (建议类型=%s)",
                    change.get("schema", "?"),
                    change["column"],
                    change["existing_type"],
                    change["incoming_type"],
                    change["target_type"],
                )
            return True
        return False

    def apply_type_changes(self, schema: str, table_name: str, changes: list):
        """按策略处理类型变化"""
        if not changes:
            return False

        for change in changes:
            change["schema"] = schema
            change["table_name"] = table_name

        if self.type_change_action == "warn":
            self.check_type_change(changes)
            return False

        if self.type_change_action == "fail":
            self.check_type_change(changes)
            details = "; ".join(
                f'{item["column"]}: {item["existing_type"]}->{item["incoming_type"]}'
                for item in changes
            )
            raise SchemaTypeChangeError(f"检测到类型变更且当前策略为 fail: {schema}.{table_name} {details}")

        if self.type_change_action != "promote":
            raise ValueError(f"未知类型变更策略: {self.type_change_action}")

        for change in changes:
            ddl = (
                f'ALTER TABLE {schema}.{table_name} '
                f'ALTER COLUMN "{change["column"]}" SET DATA TYPE {change["target_type"]}'
            )
            self.conn.execute(ddl)
            logger.info(
                "自动升型: %s.%s.%s %s -> %s",
                schema,
                table_name,
                change["column"],
                change["existing_type"],
                change["target_type"],
            )
        return True

    def sync(self, schema: str, table_name: str, df: pd.DataFrame) -> bool:
        """完整 schema 同步流程，返回是否有 schema 变更"""
        created = self.ensure_table_exists(schema, table_name, df)
        if created:
            return True

        diff = self.compare_schema(schema, table_name, df)
        changed = False

        if diff["new_columns"]:
            self.apply_add_columns(schema, table_name, diff["new_columns"])
            changed = True

        if diff["type_changes"]:
            changed = self.apply_type_changes(schema, table_name, diff["type_changes"]) or changed

        return changed
