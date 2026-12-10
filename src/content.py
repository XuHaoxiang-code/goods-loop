"""功能 9：基于内容的推荐。"""

from __future__ import annotations

import pandas as pd


def recommend_by_content(
    user_id: str, dfs: dict[str, pd.DataFrame], cfg: dict
) -> pd.DataFrame:
    """根据用户打高分的物品，找它们的相似物品，按相似度加权排序。

    - 相似度来自功能 8 的 item_sim
    - 剔除用户已经评过分的物品
    - 取前 TOP_N 条，输出 data/clean/content_topn.csv
    """
    raise NotImplementedError("功能 9：内容推荐，待实现")
