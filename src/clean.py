"""功能 3：数据清洗并落盘到 data/clean/。"""

from __future__ import annotations

import pandas as pd


def clean_and_save(dfs: dict[str, pd.DataFrame], cfg: dict) -> dict[str, pd.DataFrame]:
    """去重、补缺失、剔除非范围评分、统一类型，结果写入 paths.*_clean。"""
    raise NotImplementedError("功能 3：清洗落盘，待实现")
