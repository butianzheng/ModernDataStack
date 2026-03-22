"""加载器抽象基类"""
from abc import ABC, abstractmethod
import pandas as pd


class LoaderBase(ABC):
    """数据加载器抽象基类"""

    @abstractmethod
    def load_dataframe(self, df: pd.DataFrame, table_name: str,
                       schema: str = "raw", mode: str = "replace") -> int:
        """加载 DataFrame 到目标表，返回加载行数"""
        pass

    def replace_table(self, df: pd.DataFrame, table_name: str,
                      schema: str = "raw") -> int:
        return self.load_dataframe(df, table_name, schema, mode="replace")

    def append_table(self, df: pd.DataFrame, table_name: str,
                     schema: str = "raw") -> int:
        return self.load_dataframe(df, table_name, schema, mode="append")

    def upsert_table(self, df: pd.DataFrame, table_name: str,
                     schema: str = "raw", primary_key: str = None) -> int:
        return self.load_dataframe(df, table_name, schema, mode="upsert",
                                   primary_key=primary_key)
