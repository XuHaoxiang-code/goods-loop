"""功能 15、16、17：训练/测试划分、指标与双路对比结论。"""

from __future__ import annotations

import pandas as pd


def split_train_test(ratings: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """功能 15：每个用户随机留出 1 条 rating >= 4 的记录作为测试集。

    测试集不参与相似度与推荐计算；输出 data/clean/train.csv、test.csv。
    必须在计算相似度之前调用，避免数据泄漏。
    """
    raise NotImplementedError("功能 15：训练/测试划分，待实现")


def evaluate(
    recommendations: pd.DataFrame, test: pd.DataFrame, cfg: dict
) -> dict[str, float]:
    """功能 16：计算 Precision@10、Recall@10、Coverage。

    只使用切分后、且推荐未看过测试集的推荐结果。输出 report/metrics.csv。
    """
    raise NotImplementedError("功能 16：三个指标，待实现")


def write_compare(
    content_metrics: dict[str, float],
    cf_metrics: dict[str, float],
    cfg: dict,
) -> None:
    """功能 17：两路指标对比表 + 三行以上中文结论，写入 report/compare.md。"""
    raise NotImplementedError("功能 17：双路对比结论，待实现")
