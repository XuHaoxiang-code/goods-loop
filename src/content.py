"""功能 9：基于内容的推荐。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from load import load_config

OUTPUT_COLUMNS = [
    "user_id",
    "item_id",
    "score",
    "source_item_id",
    "source_title",
    "source_rating",
    "rank",
]


def recommend_by_content(
    user_id: str, dfs: dict[str, pd.DataFrame], cfg: dict
) -> pd.DataFrame:
    """根据用户打高分的物品，找它们的相似物品，按分数加权排序。

    - 相似度来自功能 8 的 item_sim
    - 得分 = Σ(该用户对历史高分物品的评分 × 相似度)
    - 剔除用户已经评过分的物品，取前 TOP_N 条
    """
    cols = cfg["columns"]
    i_id, i_title = cols["items"]["id"], cols["items"]["title"]
    r_user, r_item, r_score = cols["ratings"]["user"], cols["ratings"]["item"], cols["ratings"]["score"]
    top_n = cfg["recommend"]["top_n"]
    high_score = cfg["recommend"]["high_score"]

    ratings, items, sims = dfs["ratings"], dfs["items"], dfs["item_sim"]
    empty = pd.DataFrame(columns=[c for c in OUTPUT_COLUMNS if c != "rank"])

    mine = ratings[ratings[r_user] == user_id]
    liked = mine[mine[r_score] >= high_score][[r_item, r_score]]
    liked = liked.rename(columns={r_item: "item_id", r_score: "source_rating"})
    if liked.empty:
        return empty

    rated_items = set(mine[r_item])
    candidates = sims.rename(columns={"similar_item_id": "candidate_id"})
    candidates = candidates.merge(liked, on="item_id", how="inner")
    candidates = candidates[~candidates["candidate_id"].isin(rated_items)]
    if candidates.empty:
        return empty

    candidates["contribution"] = candidates["similarity"] * candidates["source_rating"]
    # 每个候选物品累加所有历史高分物品带来的分数，同时记录贡献最大的来源物品用于写理由
    total = candidates.groupby("candidate_id", as_index=False)["contribution"].sum()
    total = total.rename(columns={"contribution": "score"})
    best = candidates.sort_values(
        by=["contribution", "item_id"], ascending=[False, True]
    ).drop_duplicates(subset="candidate_id")

    result = best.merge(total, on="candidate_id")
    title_map = items.set_index(i_id)[i_title]
    result = pd.DataFrame(
        {
            "user_id": user_id,
            "item_id": result["candidate_id"],
            "score": result["score"].round(4),
            "source_item_id": result["item_id"],
            "source_title": result["item_id"].map(title_map),
            "source_rating": result["source_rating"],
        }
    )
    result = result.sort_values(by=["score", "item_id"], ascending=[False, True]).head(top_n)
    return result.reset_index(drop=True)


def build_content_topn(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """对全部用户跑内容推荐，补齐 rank 并写 data/clean/content_topn.csv。"""
    users = dfs["users"][cfg["columns"]["users"]["id"]]
    parts = [recommend_by_content(uid, dfs, cfg) for uid in users]
    parts = [part for part in parts if not part.empty]
    result = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=OUTPUT_COLUMNS[:-1])
    if not result.empty:
        result["rank"] = result.groupby("user_id").cumcount() + 1

    out = Path(cfg["paths"]["content_topn"])
    out.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(out, index=False, encoding="utf-8")
    print(f"内容推荐：{result['user_id'].nunique()} 个用户，共 {len(result)} 条 → {out}")
    return result


if __name__ == "__main__":
    # 功能 9 自测入口：uv run python src/content.py
    config = load_config()
    dfs = {
        "users": pd.read_csv(config["paths"]["users_clean"]),
        "items": pd.read_csv(config["paths"]["items_clean"]),
        "ratings": pd.read_csv(config["paths"]["ratings_clean"]),
        "item_sim": pd.read_csv(config["paths"]["item_sim"]),
    }
    build_content_topn(dfs, config)
