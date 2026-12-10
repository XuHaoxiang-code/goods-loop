"""功能 4、5：用户画像、物品标签拆分与物品画像。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from load import load_config


def _level_by_quantile(values: pd.Series) -> pd.Series:
    """按数值在全体中的分位分档：上 1/3 为高、下 1/3 为低、其余为中。"""
    pct = values.rank(pct=True)
    return pd.Series(
        np.select([pct > 2 / 3, pct > 1 / 3], ["高", "中"], default="低"),
        index=values.index,
    )


def build_user_profile(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 4：按用户统计评过多少件、平均分、最常出现的类目前 3、活跃度分档。

    输出 data/clean/user_profile.csv。
    """
    cols = cfg["columns"]
    users, items, ratings = dfs["users"], dfs["items"], dfs["ratings"]
    u_id, u_name, u_college = cols["users"]["id"], cols["users"]["name"], cols["users"]["college"]
    u_dorm, u_grade = cols["users"]["dorm_building"], cols["users"]["grade"]
    i_id, i_cat = cols["items"]["id"], cols["items"]["category"]
    r_user, r_item, r_score = cols["ratings"]["user"], cols["ratings"]["item"], cols["ratings"]["score"]

    # 每条评分带上物品类目，便于统计用户偏好的类目
    detail = ratings[[r_user, r_item, r_score]].merge(
        items[[i_id, i_cat]], left_on=r_item, right_on=i_id, how="left"
    )

    stats = detail.groupby(r_user).agg(
        rating_count=(r_score, "size"),
        avg_rating=(r_score, "mean"),
    )

    # 每个用户按类目出现次数排序，取前 3 个（次数相同按类目名排序，保证结果稳定）
    cat_counts = detail.groupby([r_user, i_cat]).size().reset_index(name="count")
    cat_counts = cat_counts.sort_values(
        by=[r_user, "count", i_cat], ascending=[True, False, True]
    )
    top_cat = cat_counts.groupby(r_user).head(3).groupby(r_user)[i_cat].agg("、".join)

    profile = users[[u_id, u_name, u_college, u_dorm, u_grade]].copy()
    profile = profile.merge(
        stats, left_on=u_id, right_index=True, how="left"
    ).merge(top_cat.rename("top_categories"), left_on=u_id, right_index=True, how="left")

    profile["rating_count"] = profile["rating_count"].fillna(0).astype(int)
    profile["avg_rating"] = profile["avg_rating"].round(2)
    profile["top_categories"] = profile["top_categories"].fillna("无")
    profile["activity_level"] = _level_by_quantile(profile["rating_count"])

    out = Path(cfg["paths"]["user_profile"])
    out.parent.mkdir(parents=True, exist_ok=True)
    profile.to_csv(out, index=False, encoding="utf-8")
    print(f"用户画像：{len(profile)} 行 → {out}")
    return profile


def split_item_tags(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 5：把 tags 列按分号拆成一行一个标签。

    输出 data/clean/item_tags.csv。
    """
    cols = cfg["columns"]["items"]
    i_id, i_tags = cols["id"], cols["tags"]
    rows: list[dict] = []
    for item_id, tags in dfs["items"][[i_id, i_tags]].itertuples(index=False):
        if pd.isna(tags) or not str(tags).strip():
            continue
        for tag in str(tags).split("；"):
            tag = tag.strip()
            if tag:
                rows.append({"item_id": item_id, "tag": tag})

    tags_df = pd.DataFrame(rows, columns=["item_id", "tag"]).drop_duplicates()
    out = Path(cfg["paths"]["item_tags"])
    out.parent.mkdir(parents=True, exist_ok=True)
    tags_df.to_csv(out, index=False, encoding="utf-8")
    print(f"标签拆分：{len(tags_df)} 行（{tags_df['item_id'].nunique()} 件物品）→ {out}")
    return tags_df


def build_item_profile(dfs: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """功能 5：统计每件物品被评次数、平均分、标签个数、热度分档。

    输出 data/clean/item_profile.csv。
    """
    cols = cfg["columns"]
    items, ratings = dfs["items"], dfs["ratings"]
    i_id, i_title, i_cat = cols["items"]["id"], cols["items"]["title"], cols["items"]["category"]
    r_item, r_score = cols["ratings"]["item"], cols["ratings"]["score"]

    stats = ratings.groupby(r_item).agg(
        rating_count=(r_score, "size"),
        avg_rating=(r_score, "mean"),
    )
    tag_counts = split_item_tags(dfs, cfg).groupby("item_id").size().rename("tag_count")

    profile = items[[i_id, i_title, i_cat]].copy()
    profile = profile.merge(stats, left_on=i_id, right_index=True, how="left")
    profile = profile.merge(tag_counts, left_on=i_id, right_index=True, how="left")

    profile["rating_count"] = profile["rating_count"].fillna(0).astype(int)
    profile["tag_count"] = profile["tag_count"].fillna(0).astype(int)
    profile["avg_rating"] = profile["avg_rating"].round(2)
    profile["popularity_level"] = _level_by_quantile(profile["rating_count"])

    out = Path(cfg["paths"]["item_profile"])
    out.parent.mkdir(parents=True, exist_ok=True)
    profile.to_csv(out, index=False, encoding="utf-8")
    print(f"物品画像：{len(profile)} 行 → {out}")
    return profile


def _load_clean(cfg: dict) -> dict[str, pd.DataFrame]:
    """读取清洗后的三张表，供本模块自测入口使用。"""
    return {
        "users": pd.read_csv(cfg["paths"]["users_clean"], dtype={"user_id": str}),
        "items": pd.read_csv(cfg["paths"]["items_clean"], dtype={"item_id": str}),
        "ratings": pd.read_csv(
            cfg["paths"]["ratings_clean"], dtype={"user_id": str, "item_id": str}
        ),
    }


if __name__ == "__main__":
    # 功能 4、5 自测入口：uv run python src/profile.py
    config = load_config()
    clean = _load_clean(config)
    build_user_profile(clean, config)
    build_item_profile(clean, config)
