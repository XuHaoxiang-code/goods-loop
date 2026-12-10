"""功能 13、14：实验图表绘制，输出到 report/figures/。"""

from __future__ import annotations

import pandas as pd


def plot_rating_distribution(ratings: pd.DataFrame, cfg: dict) -> str:
    """功能 13：评分分布图，返回图片路径。"""
    raise NotImplementedError("功能 13：评分分布图，待实现")


def plot_category_stats(items: pd.DataFrame, ratings: pd.DataFrame, cfg: dict) -> str:
    """功能 14：类目销量/平均分对比图，返回图片路径。"""
    raise NotImplementedError("功能 14：类目统计图，待实现")
