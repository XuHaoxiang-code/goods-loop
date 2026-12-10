"""功能 10、11：协同过滤推荐与冷启动兜底。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from load import load_config

CF_COLUMNS = ["user_id", "item_id", "score", "support_count", "rank"]
FALLBACK_COLUMNS = [
    "user_id",
    "item_id",
    "score",
    "strategy",
    "dorm_support",
    "global_support",
    "rank",
]


def recommend_by_usercf(
    user_id: str, matrix: pd.DataFrame, sims: pd.DataFrame, cfg: dict
) -> pd.DataFrame:
    """功能 10：邻居打高分、且该用户没见过的物品，按相似度加权算分取前 N。

    得分 = Σ(邻居相似度 × 邻居评分)，同时记录有多少个邻居支持该物品。
    """
    top_n = cfg["recommend"]["top_n"]
    high_score = cfg["recommend"]["high_score"]
    empty = pd.DataFrame(columns=CF_COLUMNS[:-1])

    neighbors = sims[sims["user_id"] == user_id]
    if neighbors.empty or user_id not in matrix.index:
        return empty

    rated_items = set(matrix.loc[user_id].dropna().index)
    sub = matrix.loc[neighbors["neighbor_id"]]

    rows = []
    for neighbor_id, row in sub.iterrows():
        highs = row[row >= high_score].dropna()
        for item_id, rating in highs.items():
            if item_id not in rated_items:
                rows.append((neighbor_id, item_id, float(rating)))
    if not rows:
        return empty

    detail = pd.DataFrame(rows, columns=["neighbor_id", "item_id", "rating"])
    detail = detail.merge(neighbors[["neighbor_id", "similarity"]], on="neighbor_id")
    detail["contribution"] = detail["similarity"] * detail["rating"]

    result = (
        detail.groupby("item_id")
        .agg(score=("contribution", "sum"), support_count=("neighbor_id", "nunique"))
        .reset_index()
    )
    result["score"] = result["score"].round(4)
    result.insert(0, "user_id", user_id)
    result = result.sort_values(by=["score", "item_id"], ascending=[False, True]).head(top_n)
    return result.reset_index(drop=True)


def build_cf_topn(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """对全部用户跑协同过滤，补齐 rank 并写 data/clean/cf_topn.csv。"""
    matrix, sims = dfs["rating_matrix"], dfs["user_sim"]
    users = dfs["users"][cfg["columns"]["users"]["id"]]
    parts = [recommend_by_usercf(uid, matrix, sims, cfg) for uid in users]
    parts = [part for part in parts if not part.empty]
    result = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=CF_COLUMNS[:-1])
    if not result.empty:
        result["rank"] = result.groupby("user_id").cumcount() + 1

    out = Path(cfg["paths"]["cf_topn"])
    out.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(out, index=False, encoding="utf-8")
    print(f"协同过滤：{result['user_id'].nunique()} 个用户，共 {len(result)} 条 → {out}")
    return result


def recommend_fallback(user_id: str, dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 11：全平台热门榜 + 同宿舍楼物品优先，结果带 strategy 标记。

    得分 = 同宿舍楼高分人数 × 100 + 全平台高分人数，
    因此排序时同宿舍楼认可的物品优先，其次才是全平台热门。
    """
    cols = cfg["columns"]
    u_id, u_dorm = cols["users"]["id"], cols["users"]["dorm_building"]
    i_id = cols["items"]["id"]
    r_user, r_item, r_score = cols["ratings"]["user"], cols["ratings"]["item"], cols["ratings"]["score"]
    top_n = cfg["recommend"]["top_n"]
    high_score = cfg["recommend"]["high_score"]

    users, ratings, items = dfs["users"], dfs["ratings"], dfs["items"]
    empty = pd.DataFrame(columns=FALLBACK_COLUMNS[:-1])

    target = users[users[u_id] == user_id]
    if target.empty:
        return empty
    dorm = target.iloc[0][u_dorm]
    dorm_users = set(users[users[u_dorm] == dorm][u_id])
    rated_items = set(ratings[ratings[r_user] == user_id][r_item])

    highs = ratings[ratings[r_score] >= high_score][[r_user, r_item]]
    global_support = highs.groupby(r_item).size()
    dorm_support = highs[highs[r_user].isin(dorm_users)].groupby(r_item).size()

    table = pd.DataFrame({"item_id": items[i_id].drop_duplicates()}).set_index("item_id")
    table["global_support"] = global_support.reindex(table.index, fill_value=0).astype(int)
    table["dorm_support"] = dorm_support.reindex(table.index, fill_value=0).astype(int)
    table["score"] = table["dorm_support"] * 100 + table["global_support"]
    table = table[~table.index.isin(rated_items)]
    table = table.sort_values(
        by=["dorm_support", "global_support", "item_id"], ascending=[False, False, True]
    ).head(top_n)

    result = table.reset_index()
    result.insert(0, "user_id", user_id)
    result["strategy"] = "popular"
    result["rank"] = range(1, len(result) + 1)
    return result[FALLBACK_COLUMNS]


def build_fallback(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """只对评分数少于 cold_start_threshold 的新用户生成兜底推荐。"""
    cols = cfg["columns"]
    u_id = cols["users"]["id"]
    r_user = cols["ratings"]["user"]
    threshold = cfg["recommend"]["cold_start_threshold"]

    counts = dfs["ratings"].groupby(r_user).size()
    users = dfs["users"][u_id]
    cold_users = [uid for uid in users if counts.get(uid, 0) < threshold]
    parts = [recommend_fallback(uid, dfs, cfg) for uid in cold_users]
    parts = [part for part in parts if not part.empty]
    result = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=FALLBACK_COLUMNS)
    print(f"冷启动兜底：{len(cold_users)} 个新用户，共 {len(result)} 条")
    return result


if __name__ == "__main__":
    # 功能 10、11 自测入口：uv run python src/usercf.py
    config = load_config()
    clean = {
        "users": pd.read_csv(config["paths"]["users_clean"]),
        "items": pd.read_csv(config["paths"]["items_clean"]),
        "ratings": pd.read_csv(config["paths"]["ratings_clean"]),
        "rating_matrix": pd.read_csv(config["paths"]["rating_matrix"], index_col="user_id"),
        "user_sim": pd.read_csv(config["paths"]["user_sim"]),
    }
    build_cf_topn(clean, config)
    build_fallback(clean, config)
