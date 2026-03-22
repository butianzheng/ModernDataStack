"""DB2 模拟器 - MVP 阶段用 CSV 文件模拟 DB2 查询"""
import os
import logging
import pandas as pd
from ingestion.base.source_base import SourceBase

logger = logging.getLogger("offline_data_platform")


class DB2MockSource(SourceBase):
    """用 CSV 文件模拟 DB2 数据源，接口与 DB2Source 一致"""

    def extract(self, last_incremental_value=None) -> pd.DataFrame:
        mock_file = self.config.get("mock_file", "")
        if not os.path.isabs(mock_file):
            from ops.config_loader import get_project_root
            mock_file = os.path.join(get_project_root(), mock_file)

        df = pd.read_csv(mock_file)

        if self.load_mode == "timestamp_incremental" and last_incremental_value:
            inc_key = self.get_incremental_key()
            df = df[df[inc_key] > last_incremental_value]
            logger.info(f"DB2Mock 增量抽取 {self.name}: {len(df)} 行 (> {last_incremental_value})")
        else:
            logger.info(f"DB2Mock 全量抽取 {self.name}: {len(df)} 行")

        return df
