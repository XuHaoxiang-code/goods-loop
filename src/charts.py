"""功能 13、14：实验图表，输出到 report/figures/。"""

from __future__ import annotations

import pandas as pd


def plot_rating_distribution(ratings: pd.DataFrame, cfg: dict) -> str:
    """功能 13：1–5 分评分分布直方图，返回图片路径。

    需设置中文字体，避免标题中文乱码。
    """
    raise NotImplementedError("功能 13：评分分布图，待实现")


def plot_top_categories(items: pd.DataFrame, cfg: dict) -> str:
    """功能 13：Top10 类目物品数柱状图，返回图片路径。"""
    raise NotImplementedError("功能 13：类目柱状图，待实现")


def plot_matrix_heatmap(matrix: pd.DataFrame, cfg: dict) -> str:
    """功能 14：评分矩阵 imshow 稀疏热力图，返回图片路径。"""
    raise NotImplementedError("功能 14：稀疏热力图，待实现")


def plot_route_compare(
    content_metrics: dict[str, float], cf_metrics: dict[str, float], cfg: dict
) -> str:
    """功能 14：两路命中数 / 覆盖率分组柱状图，返回图片路径。"""
    raise NotImplementedError("功能 14：双路对比图，待实现")
