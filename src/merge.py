"""功能 12：双路合并与推荐理由（含品类多样性约束）。"""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from load import load_config

OUTPUT_COLUMNS = ["user_id", "item_id", "score", "method", "reason", "rank"]


def _normalize(frame: pd.DataFrame) -> pd.DataFrame:
    """把一路的得分缩放到 0~1，避免两路分值量级不同导致一边压死另一边。"""
    result = frame.copy()
    max_score = result["score"].max()
    result["score"] = result["score"] / max_score if max_score and max_score > 0 else 0.0
    return result


def _reason_for_popular(row: pd.Series) -> str:
    if row["dorm_support"] > 0:
        return (
            "你是新用户，先推荐全平台热门好物；"
            f"你所在宿舍楼已有 {int(row['dorm_support'])} 位同学给它打过高分"
        )
    return "你还没有足够的评分记录，先推荐全平台热门好物"


def _pick_diverse(
    group: pd.DataFrame, top_n: int, quota: int, category_map: dict[str, str]
) -> pd.DataFrame:
    """按得分顺序挑选，单个品类最多 quota 件，名额不足时用剩余高分补满。"""
    picked: list[dict] = []
    deferred: list[dict] = []
    counts: dict[str, int] = {}
    for record in group.to_dict("records"):
        category = category_map.get(str(record["item_id"]), "未知")
        if counts.get(category, 0) < quota and len(picked) < top_n:
            counts[category] = counts.get(category, 0) + 1
            picked.append(record)
        else:
            deferred.append(record)

    if len(picked) < top_n:
        picked.extend(deferred[: top_n - len(picked)])
    return pd.DataFrame(picked)


def merge_recommendations(
    content_rec: pd.DataFrame,
    cf_rec: pd.DataFrame,
    fallback_rec: pd.DataFrame,
    cfg: dict,
    items: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """两路去重合并成总榜取 TOP_N，写 method 与一句中文理由。

    冷启动用户（在 fallback_rec 中有记录）直接使用热门兜底榜，method 为 popular。
    传入 items 时按 recommend.max_category_share 限制单品类占比，提升推荐多样性。
    输出 data/clean/recommendations.csv。
    """
    top_n = cfg["recommend"]["top_n"]
    u_col, i_col = "user_id", "item_id"
    user_ids = sorted(
        set(content_rec[u_col]) | set(cf_rec[u_col]) | set(fallback_rec[u_col])
    )
    fallback_by_user = dict(tuple(fallback_rec.groupby(u_col)))
    content_by_user = dict(tuple(content_rec.groupby(u_col)))
    cf_by_user = dict(tuple(cf_rec.groupby(u_col)))

    rows = []
    for user_id in user_ids:
        fallback = fallback_by_user.get(user_id)
        if fallback is not None and not fallback.empty:
            for _, row in fallback.sort_values("rank").head(top_n).iterrows():
                rows.append(
                    {
                        "user_id": user_id,
                        "item_id": row[i_col],
                        "score": round(float(row["score"]), 4),
                        "method": "popular",
                        "reason": _reason_for_popular(row),
                    }
                )
            continue

        content = content_by_user.get(user_id)
        cf = cf_by_user.get(user_id)
        content = _normalize(content) if content is not None else None
        cf = _normalize(cf) if cf is not None else None

        content_map = {} if content is None else content.set_index(i_col).to_dict("index")
        cf_map = {} if cf is None else cf.set_index(i_col).to_dict("index")

        for item_id in set(content_map) | set(cf_map):
            in_content = item_id in content_map
            in_cf = item_id in cf_map
            if in_content and in_cf:
                method = "both"
                score = content_map[item_id]["score"] + cf_map[item_id]["score"]
                reason = (
                    f"你给《{content_map[item_id]['source_title']}》打了 "
                    f"{content_map[item_id]['source_rating']:g} 分，这件与它很相似；"
                    f"另有 {int(cf_map[item_id]['support_count'])} 位口味相近的同学给了高分"
                )
            elif in_content:
                method = "content"
                score = content_map[item_id]["score"]
                reason = (
                    f"你给《{content_map[item_id]['source_title']}》打了 "
                    f"{content_map[item_id]['source_rating']:g} 分，这件物品与它标签相似"
                )
            else:
                method = "usercf"
                score = cf_map[item_id]["score"]
                reason = (
                    f"{int(cf_map[item_id]['support_count'])} 位与你口味相近的同学给了它高分"
                )
            rows.append(
                {
                    "user_id": user_id,
                    "item_id": item_id,
                    "score": round(float(score), 4),
                    "method": method,
                    "reason": reason,
                }
            )

    result = pd.DataFrame(rows, columns=OUTPUT_COLUMNS[:-1])
    if not result.empty:
        result = result.sort_values(
            by=["user_id", "score", "item_id"], ascending=[True, False, True]
        )
        share = float(cfg["recommend"].get("max_category_share", 1.0))
        category_map: dict[str, str] = {}
        if items is not None and not items.empty:
            cols = cfg.get("columns", {}).get("items", {})
            id_col = cols.get("id", "item_id")
            cat_col = cols.get("category", "category")
            category_map = dict(
                zip(items[id_col].astype(str), items[cat_col], strict=True)
            )
        if category_map and share < 1:
            quota = max(1, math.ceil(top_n * share))
            result = pd.concat(
                [
                    _pick_diverse(group, top_n, quota, category_map)
                    for _, group in result.groupby("user_id", sort=False)
                ],
                ignore_index=True,
            )
        else:
            result = result.groupby("user_id", group_keys=False).head(top_n).reset_index(drop=True)
        result["rank"] = result.groupby("user_id").cumcount() + 1
        result = result[OUTPUT_COLUMNS]

    out = Path(cfg["paths"]["recommendations"])
    out.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(out, index=False, encoding="utf-8")
    print(f"推荐总榜：{result['user_id'].nunique()} 个用户，共 {len(result)} 条 → {out}")
    return result


if __name__ == "__main__":
    # 功能 12 自测入口：uv run python src/merge.py
    from usercf import build_fallback

    config = load_config()
    dfs = {
        "users": pd.read_csv(config["paths"]["users_clean"]),
        "items": pd.read_csv(config["paths"]["items_clean"]),
        "ratings": pd.read_csv(config["paths"]["ratings_clean"]),
    }
    content = pd.read_csv(config["paths"]["content_topn"])
    cf = pd.read_csv(config["paths"]["cf_topn"])
    merge_recommendations(content, cf, build_fallback(dfs, config), config)
