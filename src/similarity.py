"""功能 7、8：相似度计算与近邻选取。"""

from __future__ import annotations

import numpy as np
import pandas as pd


def user_similarity(matrix: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """功能 7：用 numpy 计算用户余弦相似度并取 K 近邻（K 来自 config）。

    余弦 = np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))；
    分母为 0（孤立用户）时相似度记 0，禁止出现 nan。
    输出 data/clean/user_sim.csv。
    """
    raise NotImplementedError("功能 7：用户相似与 K 近邻，待实现")


def item_similarity(item_tags: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """功能 8：按标签集合算物品 Jaccard 相似度（交并比）。

    输出 data/clean/item_sim.csv。
    """
    raise NotImplementedError("功能 8：物品标签相似度，待实现")


def top_k_neighbors(sim: np.ndarray, k: int) -> np.ndarray:
    """取每行相似度最高的 k 个邻居下标（排除自身）。"""
    raise NotImplementedError("功能 7：近邻选取，待实现")
