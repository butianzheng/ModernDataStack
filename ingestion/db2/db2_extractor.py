"""DB2 数据源"""
import logging
import pandas as pd
from ingestion.base.source_base import SourceBase
from ingestion.db2.db2_client import DB2Client

logger = logging.getLogger("offline_data_platform")


class DB2Source(SourceBase):
    """从 DB2 数据库抽取数据"""

    def __init__(self, config: dict, db2_config: dict):
        super().__init__(config)
        self.client = DB2Client(db2_config["db2"])
        self.source_table = config["source_table"]
        self.db2_schema = db2_config["db2"].get("schema", "")

    def extract(self, last_incremental_value=None) -> pd.DataFrame:
        conn = self.client.get_connection()
        table = f"{self.db2_schema}.{self.source_table}" if self.db2_schema else self.source_table

        if self.load_mode == "timestamp_incremental" and last_incremental_value:
            inc_key = self.get_incremental_key()
            sql = f"SELECT * FROM {table} WHERE {inc_key} > ?"
            df = pd.read_sql(sql, conn, params=[last_incremental_value])
            logger.info(f"DB2 增量抽取 {table}: {len(df)} 行 (> {last_incremental_value})")
        else:
            sql = f"SELECT * FROM {table}"
            df = pd.read_sql(sql, conn)
            logger.info(f"DB2 全量抽取 {table}: {len(df)} 行")

        return df

    def close(self):
        self.client.close()
