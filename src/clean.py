"""功能 3：清洗、标准化并落盘到 data/clean/。"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from load import load_config, load_raw, parse_datetime

STANDARD_GRADES = {"大一", "大二", "大三", "大四"}
GRADE_ALIAS = {
    "1": "大一",
    "2": "大二",
    "3": "大三",
    "4": "大四",
    "大3": "大三",
    "2023级": "大一",
    "2024级": "大二",
    "2025级": "大三",
    "2026级": "大一",
    "freshman": "大一",
    "sophomore": "大二",
    "junior": "大三",
    "senior": "大四",
}
STANDARD_CATEGORIES = {"图书", "数码", "服饰", "运动", "生活", "美妆", "文具", "电器"}
CATEGORY_ALIAS = {"书籍": "图书", "书": "图书", "电子产品": "数码", "数码产品": "数码"}
BEHAVIOR_ALIAS = {"购买": "成交"}
CHINESE_SCORE = {"一分": 1, "二分": 2, "三分": 3, "四分": 4, "五分": 5}
BEHAVIOR_PRIORITY = {"成交": 3, "收藏": 2, "浏览": 1, "未知": 0}


def _strip(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().replace({"nan": np.nan, "None": np.nan, "": np.nan})


def _normalize_tags(text: str) -> str:
    """把用分号堆在一起的标签拆开、去空、去重后重新拼接。"""
    if pd.isna(text):
        return ""
    parts = [part.strip() for part in re.split(r"[；;]", str(text))]
    seen: list[str] = []
    for part in parts:
        if part and part not in seen:
            seen.append(part)
    return "；".join(seen)


def _normalize_date(series: pd.Series) -> pd.Series:
    """把多种写法统一成 YYYY-MM-DD HH:MM:SS，解析失败置空。"""
    parsed = parse_datetime(series)
    return parsed.dt.strftime("%Y-%m-%d %H:%M:%S").fillna("")


def clean_users(users: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """用户表：去重、补缺失、年级标准化。"""
    cols = cfg["columns"]["users"]
    df = users.copy()
    for col in df.columns:
        df[col] = _strip(df[col])

    df = df.drop_duplicates()
    df = df.drop_duplicates(subset=[cols["id"]], keep="first")

    df[cols["name"]] = df[cols["name"]].fillna("未知用户")
    df[cols["college"]] = df[cols["college"]].fillna("未知学院")
    df[cols["dorm_building"]] = df[cols["dorm_building"]].fillna("未知宿舍楼")

    def norm_grade(value) -> str:
        if pd.isna(value):
            return "未知"
        text = str(value).strip()
        if text in STANDARD_GRADES:
            return text
        return GRADE_ALIAS.get(text) or GRADE_ALIAS.get(text.lower()) or "未知"

    df[cols["grade"]] = df[cols["grade"]].map(norm_grade)
    return df.reset_index(drop=True)


def clean_items(items: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """物品表：去重、补缺失、价格转数值、标签与日期标准化。"""
    cols = cfg["columns"]["items"]
    df = items.copy()
    for col in df.columns:
        df[col] = _strip(df[col])

    df = df.drop_duplicates()
    df = df.drop_duplicates(subset=[cols["id"]], keep="first")

    df[cols["title"]] = df[cols["title"]].fillna("未命名物品")

    def norm_category(value) -> str:
        if pd.isna(value):
            return "其他"
        text = str(value).strip()
        if text in STANDARD_CATEGORIES:
            return text
        return CATEGORY_ALIAS.get(text, "其他")

    df[cols["category"]] = df[cols["category"]].map(norm_category)

    # 价格：支持「99元」「免费」，负数与非数值置空后用类目中位数、全局中位数补齐
    raw_price = df[cols["price_orig"]].astype(str).str.strip()
    price = pd.to_numeric(raw_price.str.extract(r"(\d+(?:\.\d+)?)")[0], errors="coerce")
    price = price.mask(raw_price.str.match(r"^-\d", na=False))
    price = price.mask(raw_price.str.contains("免费", na=False), 0.0)
    price = price.where(price >= 0)
    category_median = price.groupby(df[cols["category"]]).transform("median")
    price = price.fillna(category_median).fillna(price.median()).round(2)
    df[cols["price_orig"]] = price

    df[cols["tags"]] = df[cols["tags"]].map(_normalize_tags)
    df[cols["published_at"]] = _normalize_date(df[cols["published_at"]])
    return df.reset_index(drop=True)


def clean_ratings(
    ratings: pd.DataFrame, cfg: dict, users: pd.DataFrame, items: pd.DataFrame
) -> pd.DataFrame:
    """评分表：类型转换、越界剔除、孤儿剔除、行为与日期标准化、去重。"""
    cols = cfg["columns"]["ratings"]
    df = ratings.copy()
    for col in df.columns:
        df[col] = _strip(df[col])

    score = pd.to_numeric(df[cols["score"]].replace(CHINESE_SCORE), errors="coerce")
    min_score, max_score = cfg["recommend"]["min_score"], cfg["recommend"]["max_score"]
    df[cols["score"]] = score
    df = df[df[cols["score"]].between(min_score, max_score)]

    df = df[df[cols["user"]].isin(users[cfg["columns"]["users"]["id"]])]
    df = df[df[cols["item"]].isin(items[cfg["columns"]["items"]["id"]])]

    behavior = df[cols["behavior"]].map(lambda v: BEHAVIOR_ALIAS.get(v, v) if pd.notna(v) else v)
    df[cols["behavior"]] = behavior.where(behavior.isin(cfg["behaviors"]), "未知")

    df[cols["created_at"]] = _normalize_date(df[cols["created_at"]])
    df[cols["id"]] = pd.to_numeric(df[cols["id"]], errors="coerce")
    df = df.dropna(subset=[cols["id"]])
    df[cols["id"]] = df[cols["id"]].astype(int)
    df = df.drop_duplicates(subset=[cols["id"]], keep="first")

    # 同一用户对同一物品保留一条：成交 > 收藏 > 浏览，其次取时间最新的
    df["_priority"] = df[cols["behavior"]].map(BEHAVIOR_PRIORITY).fillna(0)
    df = df.sort_values(by=["_priority", cols["created_at"]], ascending=[False, False])
    df = df.drop_duplicates(subset=[cols["user"], cols["item"]], keep="first")
    df = df.drop(columns="_priority")
    df = df.sort_values(by=[cols["id"]]).reset_index(drop=True)
    return df


def clean_and_save(dfs: dict[str, pd.DataFrame], cfg: dict) -> dict[str, pd.DataFrame]:
    """按功能 2 的发现逐类清洗，写回 data/clean/ 三份 CSV，并打印前后行数。"""
    users = clean_users(dfs["users"], cfg)
    items = clean_items(dfs["items"], cfg)
    ratings = clean_ratings(dfs["ratings"], cfg, users, items)

    cleaned = {"users": users, "items": items, "ratings": ratings}
    targets = {
        "users": cfg["paths"]["users_clean"],
        "items": cfg["paths"]["items_clean"],
        "ratings": cfg["paths"]["ratings_clean"],
    }
    for name, df in cleaned.items():
        out = Path(targets[name])
        out.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out, index=False, encoding="utf-8")
        before = len(dfs[name])
        print(f"{name}：清洗前 {before} 行 → 清洗后 {len(df)} 行（-{before - len(df)}），已写入 {out}")
    return cleaned


if __name__ == "__main__":
    # 功能 3 自测入口：uv run python src/clean.py
    config = load_config()
    clean_and_save(load_raw(config), config)
