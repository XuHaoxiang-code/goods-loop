"""功能 12：双路合并与推荐理由。"""

from __future__ import annotations

import pandas as pd


def merge_recommendations(
    content_rec: pd.DataFrame, cf_rec: pd.DataFrame, cfg: dict
) -> pd.DataFrame:
    """两路去重合并成总榜取 TOP_N。

    每条写 method（content / usercf / both / popular）和一句中文理由，
    理由必须对上具体事实（哪件历史高分物品、命中了哪个标签）。
    输出 data/clean/recommendations.csv。
    """
    raise NotImplementedError("功能 12：合并与推荐理由，待实现")
