"""RawDuckDBLoader - 将 DataFrame 写入 DuckDB raw 表"""
import logging
import pandas as pd
from ingestion.base.loader_base import LoaderBase
from ingestion.base.schema_sync import SchemaSync

logger = logging.getLogger("offline_data_platform")


class RawDuckDBLoader(LoaderBase):
    """DuckDB raw 表加载器"""

    def __init__(self, conn, runtime_config=None):
        self.conn = conn
        runtime_config = runtime_config or {}
        schema_sync_config = runtime_config.get("schema_sync", {}) or {}
        type_change_action = schema_sync_config.get("on_type_change", "promote")
        self.schema_sync = SchemaSync(conn, type_change_action=type_change_action)

    def _get_insert_cols(self, df: pd.DataFrame, schema: str, table_name: str) -> list:
        """获取目标表与 DataFrame 交集列（排除 _loaded_at）"""
        cols = self.conn.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = ? AND table_name = ? AND column_name != '_loaded_at'",
            [schema, table_name]
        ).fetchall()
        col_names = [c[0] for c in cols]
        return [c for c in col_names if c in df.columns]

    def load_dataframe(self, df: pd.DataFrame, table_name: str,
                       schema: str = "raw", mode: str = "replace",
                       primary_key: str = None) -> int:
        """加载 DataFrame 到 DuckDB 表"""
        self.schema_sync.sync(schema, table_name, df)

        if mode == "replace":
            self.conn.execute(f"DELETE FROM {schema}.{table_name}")
            logger.info(f"清空表: {schema}.{table_name}")

        self.conn.register("_tmp_df", df)
        insert_cols = self._get_insert_cols(df, schema, table_name)
        col_list = ", ".join(f'"{c}"' for c in insert_cols)

        if mode == "upsert":
            if not primary_key:
                raise ValueError("upsert 模式需要指定 primary_key")
            if primary_key not in insert_cols:
                raise ValueError(f"primary_key '{primary_key}' 不在可用列中")

            # 删除已存在的行，再插入新数据
            self.conn.execute(
                f'DELETE FROM {schema}.{table_name} '
                f'WHERE "{primary_key}" IN (SELECT "{primary_key}" FROM _tmp_df)'
            )
            logger.info(f"upsert 删除已有匹配行: {schema}.{table_name}")

        self.conn.execute(
            f'INSERT INTO {schema}.{table_name} ({col_list}) '
            f'SELECT {col_list} FROM _tmp_df'
        )
        self.conn.unregister("_tmp_df")

        rows_loaded = len(df)
        logger.info(f"写入 {schema}.{table_name}: {rows_loaded} 行 (mode={mode})")
        return rows_loaded
