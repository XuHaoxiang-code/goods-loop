"""功能 6：构建用户-物品评分矩阵。"""

from __future__ import annotations

import pandas as pd


def build_matrix(train: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, float]:
    """用 pivot 把长表转宽表：一行一个用户、一列一件物品，没评过的留空。

    返回 (矩阵, 填充率)；矩阵落盘 data/clean/rating_matrix.csv。
    注意：必须是切分后的训练集，避免数据泄漏。
    """
    raise NotImplementedError("功能 6：评分矩阵与填充率，待实现")
