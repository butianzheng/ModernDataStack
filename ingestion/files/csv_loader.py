"""CSV 数据源"""
import os
import pandas as pd
from ingestion.base.source_base import SourceBase


class CSVSource(SourceBase):
    """从 CSV 文件抽取数据"""

    def extract(self) -> pd.DataFrame:
        file_path = self.config["file_path"]
        # 支持相对路径（相对于项目根目录）
        if not os.path.isabs(file_path):
            from ops.config_loader import get_project_root
            file_path = os.path.join(get_project_root(), file_path)

        encoding = self.config.get("encoding", "utf-8")
        delimiter = self.config.get("delimiter", ",")

        df = pd.read_csv(file_path, encoding=encoding, delimiter=delimiter)
        return df
