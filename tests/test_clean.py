"""功能 3 的测试：清洗、标准化并落盘。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from clean import clean_and_save, clean_items, clean_ratings, clean_users


def make_cfg(clean_dir: Path | str = "data/clean") -> dict:
    clean_dir = Path(clean_dir)
    return {
        "paths": {
            "users_clean": str(clean_dir / "users_clean.csv"),
            "items_clean": str(clean_dir / "items_clean.csv"),
            "ratings_clean": str(clean_dir / "ratings_clean.csv"),
        },
        "columns": {
            "users": {
                "id": "user_id",
                "name": "name",
                "college": "college",
                "dorm_building": "dorm_building",
                "grade": "grade",
            },
            "items": {
                "id": "item_id",
                "title": "title",
                "category": "category",
                "price_orig": "price_orig",
                "tags": "tags",
                "published_at": "published_at",
            },
            "ratings": {
                "id": "rating_id",
                "user": "user_id",
                "item": "item_id",
                "score": "rating",
                "behavior": "behavior",
                "created_at": "created_at",
            },
        },
        "behaviors": ["浏览", "收藏", "成交"],
        "recommend": {"min_score": 1, "max_score": 5},
    }


def make_dfs() -> dict[str, pd.DataFrame]:
    users = pd.DataFrame(
        {
            "user_id": ["U1", "U2", "U2", "U3", "U4"],
            "name": ["甲", "乙", "乙二", "丙", "丁"],
            "college": ["计算机", None, "计算机", "计算机", "计算机"],
            "dorm_building": ["1栋", "2栋", "2栋", "3栋", "4栋"],
            "grade": ["大一", "1", "大三", "大3", "Freshman"],
        }
    )
    items = pd.DataFrame(
        {
            "item_id": ["I1", "I2", "I3", "I4", "I1"],
            "title": ["t1", "t2", None, "t4", "重复标题"],
            "category": ["图书", "书籍", None, "数码", "图书"],
            "price_orig": ["99元", "-5", "免费", "50", "10"],
            "tags": ["图书；；考研", "二手;", " 图书 ； 考研 ", "a;b;", "x"],
            "published_at": ["2026年9月3日", "unknown", "2026/9/2", "2026-01-01", "2026-01-02"],
        }
    )
    ratings = pd.DataFrame(
        {
            "rating_id": ["1", "2", "3", "4", "5", "6", "1", "7"],
            "user_id": ["U1", "U1", "U2", "U1", "U1", "U9", "U1", "U2"],
            "item_id": ["I1", "I1", "I2", "I2", "I3", "I1", "I1", "I3"],
            "rating": ["5", "3", "五分", "10", "-1", "4", "2", "4"],
            "behavior": ["浏览", "收藏", "购买", "成交", "浏览", "浏览", "浏览", None],
            "created_at": [
                "2026-09-01 10:00:00",
                "2026-09-02 10:00:00",
                "2026/9/1 10:00",
                "2026-09-04 10:00:00",
                "2026-09-05 10:00:00",
                "2026-09-06 10:00:00",
                "2026-09-07 10:00:00",
                "unknown",
            ],
        }
    )
    return {"users": users, "items": items, "ratings": ratings}


def test_clean_users_dedup_fill_and_normalize():
    cfg = make_cfg()
    df = clean_users(make_dfs()["users"], cfg)

    assert len(df) == 4
    assert df["user_id"].is_unique
    u2 = df.set_index("user_id").loc["U2"]
    assert u2["college"] == "未知学院"
    assert u2["grade"] == "大一"
    grades = df.set_index("user_id")["grade"].to_dict()
    assert grades["U3"] == "大三"
    assert grades["U4"] == "大一"


def test_clean_items_normalize_price_tags_and_dates():
    cfg = make_cfg()
    df = clean_items(make_dfs()["items"], cfg).set_index("item_id")

    assert len(df) == 4
    assert df.loc["I1", "price_orig"] == 99.0
    assert df.loc["I1", "tags"] == "图书；考研"
    assert df.loc["I1", "published_at"] == "2026-09-03 00:00:00"

    assert df.loc["I2", "category"] == "图书"
    assert df.loc["I2", "price_orig"] >= 0
    assert df.loc["I2", "tags"] == "二手"

    assert df.loc["I3", "title"] == "未命名物品"
    assert df.loc["I3", "category"] == "其他"
    assert df.loc["I3", "price_orig"] == 0.0
    assert df.loc["I3", "tags"] == "图书；考研"
    assert df.loc["I3", "published_at"] == "2026-09-02 00:00:00"

    assert df.loc["I4", "tags"] == "a；b"
    assert df["price_orig"].notna().all()


def test_clean_ratings_filter_and_dedup():
    cfg = make_cfg()
    dfs = make_dfs()
    users = clean_users(dfs["users"], cfg)
    items = clean_items(dfs["items"], cfg)
    df = clean_ratings(dfs["ratings"], cfg, users, items).set_index("rating_id")

    # 越界 10/-1 与孤儿 U9 被剔除，rating_id 重复保留首条，(U1, I1) 保留收藏那条
    assert list(df.index) == [2, 3, 7]
    assert df.loc[2, "rating"] == 3.0
    assert df.loc[3, "rating"] == 5.0
    assert df.loc[3, "behavior"] == "成交"
    assert df.loc[3, "created_at"] == "2026-09-01 10:00:00"
    assert df.loc[7, "behavior"] == "未知"
    assert df.loc[7, "created_at"] == ""
    assert df["rating"].between(1, 5).all()
    assert not df.duplicated(subset=["user_id", "item_id"]).any()


def test_clean_and_save_writes_three_csv(tmp_path):
    cfg = make_cfg(tmp_path)
    cleaned = clean_and_save(make_dfs(), cfg)

    for name in ("users", "items", "ratings"):
        path = Path(cfg["paths"][f"{name}_clean"])
        assert path.exists()
        assert len(pd.read_csv(path)) == len(cleaned[name])


@pytest.mark.skipif(
    not all((ROOT / "data" / "raw" / f).exists() for f in ("users.csv", "items.csv", "ratings.csv")),
    reason="data/raw 下缺少原始数据文件",
)
def test_clean_real_data_contract(monkeypatch, tmp_path):
    from load import load_config, load_raw

    monkeypatch.chdir(ROOT)
    cfg = load_config(ROOT / "config.yaml")
    cfg["paths"] = {
        key: (str(tmp_path / Path(value).name) if key.endswith("_clean") else value)
        for key, value in cfg["paths"].items()
    }
    dfs = load_raw(cfg)
    cleaned = clean_and_save(dfs, cfg)

    ratings = cleaned["ratings"]
    assert ratings["rating"].between(1, 5).all()
    assert ratings["rating"].notna().all()
    assert ratings["behavior"].isin(["浏览", "收藏", "成交", "未知"]).all()
    assert not ratings.duplicated(subset=["user_id", "item_id"]).any()
    assert ratings["user_id"].isin(cleaned["users"]["user_id"]).all()
    assert ratings["item_id"].isin(cleaned["items"]["item_id"]).all()
    assert cleaned["items"]["price_orig"].notna().all()
