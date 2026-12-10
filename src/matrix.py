"""功能 6：构建用户-商品评分矩阵。"""

from __future__ import annotations

import pandas as pd


def build_matrix(ratings: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """pivot 成 用户 × 商品 矩阵，缺失值置 0，并落盘 data/clean/rating_matrix.csv。"""
    raise NotImplementedError("功能 6：评分矩阵，待实现")
