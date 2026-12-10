"""功能 15、16：训练/测试集切分与推荐指标评估。"""

from __future__ import annotations

import pandas as pd


def split_train_test(ratings: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """功能 15：按 test_ratio 为每个用户切出测试集。"""
    raise NotImplementedError("功能 15：数据集切分，待实现")


def evaluate(
    train: pd.DataFrame, test: pd.DataFrame, cfg: dict
) -> dict[str, float]:
    """功能 16：计算 Precision@K / Recall@K / HitRate 等指标，结果写入 report/compare.md。"""
    raise NotImplementedError("功能 16：指标评估，待实现")
