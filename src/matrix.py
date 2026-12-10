"""功能 6：构建用户-物品评分矩阵。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from load import load_config


def build_matrix(ratings: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, float]:
    """用 pivot 把长表转宽表：一行一个用户、一列一件物品，没评过的留空。

    返回 (矩阵, 填充率)；矩阵落盘 data/clean/rating_matrix.csv。
    注意：正式流程请传入切分后的训练集，避免数据泄漏。
    """
    cols = cfg["columns"]["ratings"]
    matrix = ratings.pivot_table(
        index=cols["user"], columns=cols["item"], values=cols["score"], aggfunc="mean"
    )

    total_cells = matrix.shape[0] * matrix.shape[1]
    filled_cells = int(matrix.notna().sum().sum())
    fill_rate = filled_cells / total_cells if total_cells else 0.0

    out = Path(cfg["paths"]["rating_matrix"])
    out.parent.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(out, index_label=cols["user"], encoding="utf-8")

    print(
        f"评分矩阵：{matrix.shape[0]} 个用户 × {matrix.shape[1]} 件物品，"
        f"有评分 {filled_cells} 格，填充率 {fill_rate:.2%}（稀疏度 {1 - fill_rate:.2%}）"
        f"→ {out}"
    )
    return matrix, fill_rate


if __name__ == "__main__":
    # 功能 6 自测入口：uv run python src/matrix.py
    config = load_config()
    ratings = pd.read_csv(
        config["paths"]["ratings_clean"], dtype={"user_id": str, "item_id": str}
    )
    build_matrix(ratings, config)
