"""功能 7、8：相似度计算与近邻选取。"""

from __future__ import annotations

import pandas as pd


def compute_similarity(matrix: pd.DataFrame) -> pd.DataFrame:
    """功能 7：计算用户-用户（或商品-商品）余弦相似度矩阵。"""
    raise NotImplementedError("功能 7：相似度，待实现")


def top_k_neighbors(sim: pd.DataFrame, k: int) -> pd.DataFrame:
    """功能 8：为每一行取相似度最高的 k 个近邻，k 来自 config 的 NEIGHBOR_K。"""
    raise NotImplementedError("功能 8：近邻选取，待实现")
