"""功能 7、8：相似度计算与近邻选取。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from load import load_config


def top_k_neighbors(sim: np.ndarray, k: int) -> np.ndarray:
    """取每行相似度最高的 k 个邻居下标（排除自身）。

    输入是完整的 n×n 相似度矩阵，返回形状为 (n, min(k, n-1)) 的下标数组。
    """
    n = sim.shape[0]
    if n <= 1:
        return np.empty((n, 0), dtype=int)
    work = sim.astype(float).copy()
    np.fill_diagonal(work, -np.inf)
    k = min(k, n - 1)
    return np.argsort(-work, axis=1)[:, :k]


def _cosine_matrix(values: np.ndarray) -> np.ndarray:
    """余弦相似度 = 点积 ÷ 长度乘积；分母为 0 时记 0，避免出现 nan。"""
    dot = values @ values.T
    norm = np.linalg.norm(values, axis=1)
    denom = np.outer(norm, norm)
    sim = np.zeros_like(dot, dtype=float)
    np.divide(dot, denom, out=sim, where=denom > 0)
    np.fill_diagonal(sim, 0.0)
    return sim


def user_similarity(matrix: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """功能 7：用 numpy 计算用户余弦相似度并取 K 近邻（K 来自 config）。

    缺失评分按 0 参与计算；输出长表
    data/clean/user_sim.csv（user_id, neighbor_id, similarity），每个用户最多 K 行。
    """
    users = matrix.index.to_numpy()
    values = matrix.fillna(0).to_numpy(dtype=float)
    sim = _cosine_matrix(values)

    k = cfg["recommend"]["neighbor_k"]
    neighbors = top_k_neighbors(sim, k)

    rows = []
    for i, user in enumerate(users):
        for j in neighbors[i]:
            rows.append(
                {"user_id": user, "neighbor_id": users[j], "similarity": round(float(sim[i, j]), 4)}
            )
    result = pd.DataFrame(rows, columns=["user_id", "neighbor_id", "similarity"])

    out = Path(cfg["paths"]["user_sim"])
    out.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(out, index=False, encoding="utf-8")
    print(f"用户相似度：{len(users)} 个用户，每人取前 {k} 个近邻，共 {len(result)} 行 → {out}")
    return result


def item_similarity(item_tags: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """功能 8：按标签集合算物品 Jaccard 相似度（交并比）。

    输出 data/clean/item_sim.csv（item_id, similar_item_id, similarity），
    每件物品只保留相似度大于 0 的前 similar_items 个。
    """
    items = sorted(item_tags["item_id"].dropna().unique())
    index = {item: i for i, item in enumerate(items)}

    # 物品 × 标签 的 0/1 矩阵
    tag_index = {tag: i for i, tag in enumerate(sorted(item_tags["tag"].dropna().unique()))}
    binary = np.zeros((len(items), len(tag_index)), dtype=float)
    for item_id, tag in item_tags[["item_id", "tag"]].itertuples(index=False):
        binary[index[item_id], tag_index[tag]] = 1.0

    intersection = binary @ binary.T
    sizes = binary.sum(axis=1)
    union = np.add.outer(sizes, sizes) - intersection
    sim = np.zeros_like(intersection)
    np.divide(intersection, union, out=sim, where=union > 0)
    np.fill_diagonal(sim, 0.0)

    limit = cfg["recommend"]["similar_items"]
    rows = []
    for i, item in enumerate(items):
        order = np.argsort(-sim[i])
        for rank, j in enumerate(order):
            if rank >= limit or sim[i, j] <= 0:
                break
            rows.append(
                {"item_id": item, "similar_item_id": items[j], "similarity": round(float(sim[i, j]), 4)}
            )
    result = pd.DataFrame(rows, columns=["item_id", "similar_item_id", "similarity"])

    out = Path(cfg["paths"]["item_sim"])
    out.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(out, index=False, encoding="utf-8")
    print(f"物品相似度：{len(items)} 件物品，每件最多 {limit} 个相似物品，共 {len(result)} 行 → {out}")
    return result


if __name__ == "__main__":
    # 功能 7、8 自测入口：uv run python src/similarity.py
    config = load_config()
    rating_matrix = pd.read_csv(config["paths"]["rating_matrix"], index_col="user_id")
    user_similarity(rating_matrix, config)

    tags = pd.read_csv(
        config["paths"]["item_tags"], dtype={"item_id": str, "tag": str}
    )
    item_similarity(tags, config)
