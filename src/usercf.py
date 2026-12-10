"""功能 10、11：协同过滤推荐与冷启动兜底。"""

from __future__ import annotations

import pandas as pd


def recommend_by_usercf(
    user_id: str, matrix: pd.DataFrame, neighbors: pd.DataFrame, cfg: dict
) -> pd.DataFrame:
    """功能 10：用近邻加权评分预测，输出 TOP_N 未评分商品。"""
    raise NotImplementedError("功能 10：UserCF，待实现")


def recommend_fallback(user_id: str, dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 11：冷启动兜底（热门商品 / 高分商品）。"""
    raise NotImplementedError("功能 11：兜底推荐，待实现")
