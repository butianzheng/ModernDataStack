"""Excel 数据源"""
import os
import pandas as pd
from ingestion.base.source_base import SourceBase


class ExcelSource(SourceBase):
    """从 Excel 文件抽取数据"""

    def extract(self) -> pd.DataFrame:
        file_path = self.config["file_path"]
        if not os.path.isabs(file_path):
            from ops.config_loader import get_project_root
            file_path = os.path.join(get_project_root(), file_path)

        sheet_name = self.config.get("sheet_name", 0)

        df = pd.read_excel(file_path, sheet_name=sheet_name, engine="openpyxl")
        return df
