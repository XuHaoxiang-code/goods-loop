"""功能 10、11：协同过滤推荐与冷启动兜底。"""

from __future__ import annotations

import numpy as np
import pandas as pd


def recommend_by_usercf(
    user_id: str, matrix: pd.DataFrame, neighbors: np.ndarray, cfg: dict
) -> pd.DataFrame:
    """功能 10：邻居打高分、且该用户没见过的物品，按相似度加权算分取前 N。

    输出 data/clean/cf_topn.csv。
    """
    raise NotImplementedError("功能 10：协同过滤，待实现")


def recommend_fallback(user_id: str, dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 11：评分数少于 cold_start_threshold 的用户走兜底。

    策略 = 全平台热门榜 + 同宿舍楼物品优先，结果带 strategy 标记（popular 等）。
    """
    raise NotImplementedError("功能 11：冷启动兜底，待实现")
