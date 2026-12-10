"""功能 4、5：用户画像与商品标签。"""

from __future__ import annotations

import pandas as pd


def build_user_profile(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 4：按用户聚合评分次数、平均分、偏好类目等画像特征。"""
    raise NotImplementedError("功能 4：用户画像，待实现")


def build_item_tags(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 5：为商品生成类目/价格区间等标签。"""
    raise NotImplementedError("功能 5：商品标签，待实现")
