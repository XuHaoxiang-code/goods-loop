"""功能 2：数据质检。

检查缺失值、重复记录、评分越界、非法 ID 引用等问题，输出质检报告。
"""

from __future__ import annotations

import pandas as pd


def check_quality(dfs: dict[str, pd.DataFrame], cfg: dict) -> dict:
    """对所有表做质量检查，返回可直接写入 report/quality.md 的结构化结果。

    - 缺失值统计
    - 重复记录
    - 评分是否在 [min_score, max_score] 范围内
    - ratings 中的 user_id / item_id 是否都能在对应表中找到
    """
    raise NotImplementedError("功能 2：数据质检，待实现")
