"""功能 4、5：用户画像与物品标签拆分。"""

from __future__ import annotations

import pandas as pd


def build_user_profile(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 4：按用户统计评过多少件、平均分、最常出现的类目前 3、活跃度分档。

    输出 data/clean/user_profile.csv。
    """
    raise NotImplementedError("功能 4：用户画像，待实现")


def split_item_tags(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 5：把 tags 列按分号拆成一行一个标签。

    输出 data/clean/item_tags.csv。
    """
    raise NotImplementedError("功能 5：标签拆分，待实现")


def build_item_profile(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 5：统计每件物品被评次数、平均分、标签个数、热度分档。

    输出 data/clean/item_profile.csv。
    """
    raise NotImplementedError("功能 5：物品画像，待实现")
