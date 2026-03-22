"""数据源抽象基类"""
from abc import ABC, abstractmethod
from typing import Optional
import pandas as pd


class SourceBase(ABC):
    """所有数据源的抽象基类"""

    def __init__(self, config: dict):
        self.config = config
        self.name = config["name"]
        self.raw_table = config["raw_table"]
        self.load_mode = config.get("load_mode", "full_refresh")

    @abstractmethod
    def extract(self) -> pd.DataFrame:
        """抽取数据，返回 DataFrame"""
        pass

    def get_primary_key(self) -> str:
        return self.config.get("primary_key", "")

    def get_incremental_key(self) -> Optional[str]:
        return self.config.get("incremental_key")

    def get_schema(self) -> dict:
        """返回字段名 -> 类型的映射（从 extract 结果推断）"""
        df = self.extract()
        return {col: str(df[col].dtype) for col in df.columns}
