"""功能 9：基于内容的推荐。"""

from __future__ import annotations

import pandas as pd


def recommend_by_content(user_id: str, dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """根据用户历史偏好类目/标签，推荐同标签下的高分商品。"""
    raise NotImplementedError("功能 9：内容推荐，待实现")
