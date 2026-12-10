"""功能 4、5 的测试：用户画像、标签拆分与物品画像。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from profile import build_item_profile, build_user_profile, split_item_tags

COLUMNS = {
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
}


def make_cfg(tmp_path: Path) -> dict:
    return {
        "paths": {
            "user_profile": str(tmp_path / "user_profile.csv"),
            "item_tags": str(tmp_path / "item_tags.csv"),
            "item_profile": str(tmp_path / "item_profile.csv"),
        },
        "columns": COLUMNS,
    }


def make_dfs() -> dict[str, pd.DataFrame]:
    users = pd.DataFrame(
        {
            "user_id": ["U1", "U2", "U3"],
            "name": ["甲", "乙", "丙"],
            "college": ["计算机", "计算机", "外语"],
            "dorm_building": ["1栋", "2栋", "3栋"],
            "grade": ["大一", "大二", "大三"],
        }
    )
    items = pd.DataFrame(
        {
            "item_id": ["I1", "I2", "I3", "I4"],
            "title": ["书1", "书2", "电脑", "衣架"],
            "category": ["图书", "图书", "数码", "生活"],
            "price_orig": [10.0, 20.0, 3000.0, 15.0],
            "tags": ["考研；图书；考研", "二手", "", "生活；宿舍必备"],
            "published_at": ["2026-09-01 00:00:00"] * 4,
        }
    )
    ratings = pd.DataFrame(
        {
            "rating_id": [1, 2, 3, 4, 5],
            "user_id": ["U1", "U1", "U1", "U2", "U2"],
            "item_id": ["I1", "I2", "I3", "I1", "I4"],
            "rating": [5.0, 4.0, 2.0, 3.0, 5.0],
            "behavior": ["成交", "收藏", "浏览", "收藏", "成交"],
            "created_at": ["2026-09-01 10:00:00"] * 5,
        }
    )
    return {"users": users, "items": items, "ratings": ratings}


def test_build_user_profile(tmp_path):
    cfg = make_cfg(tmp_path)
    profile = build_user_profile(make_dfs(), cfg).set_index("user_id")

    assert len(profile) == 3  # 没评过分的用户也要保留
    assert profile.loc["U1", "rating_count"] == 3
    assert profile.loc["U1", "avg_rating"] == pytest.approx(3.67)
    assert profile.loc["U1", "top_categories"] == "图书、数码"
    assert profile.loc["U1", "activity_level"] == "高"

    assert profile.loc["U2", "rating_count"] == 2
    assert profile.loc["U2", "avg_rating"] == pytest.approx(4.0)
    assert profile.loc["U2", "top_categories"] == "图书、生活"
    assert profile.loc["U2", "activity_level"] == "中"

    assert profile.loc["U3", "rating_count"] == 0
    assert pd.isna(profile.loc["U3", "avg_rating"])
    assert profile.loc["U3", "top_categories"] == "无"
    assert profile.loc["U3", "activity_level"] == "低"

    assert Path(cfg["paths"]["user_profile"]).exists()


def test_split_item_tags(tmp_path):
    cfg = make_cfg(tmp_path)
    tags = split_item_tags(make_dfs(), cfg)

    assert set(tags.columns) == {"item_id", "tag"}
    assert set(tags.loc[tags["item_id"] == "I1", "tag"]) == {"考研", "图书"}
    assert len(tags[tags["item_id"] == "I1"]) == 2  # 重复标签只保留一行
    assert not tags["item_id"].eq("I3").any()  # 空标签不产生记录
    assert Path(cfg["paths"]["item_tags"]).exists()


def test_build_item_profile(tmp_path):
    cfg = make_cfg(tmp_path)
    profile = build_item_profile(make_dfs(), cfg).set_index("item_id")

    assert len(profile) == 4
    assert profile.loc["I1", "rating_count"] == 2
    assert profile.loc["I1", "avg_rating"] == pytest.approx(4.0)
    assert profile.loc["I1", "tag_count"] == 2
    assert profile.loc["I1", "popularity_level"] == "高"
    assert profile.loc["I2", "rating_count"] == 1
    assert profile.loc["I3", "tag_count"] == 0
    assert Path(cfg["paths"]["item_profile"]).exists()


CLEAN_FILES = ("users_clean.csv", "items_clean.csv", "ratings_clean.csv")


@pytest.mark.skipif(
    not all((ROOT / "data" / "clean" / name).exists() for name in CLEAN_FILES),
    reason="data/clean 下缺少清洗后的数据",
)
def test_profile_on_real_clean_data(tmp_path):
    import yaml

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["paths"].update(
        {
            "user_profile": str(tmp_path / "user_profile.csv"),
            "item_tags": str(tmp_path / "item_tags.csv"),
            "item_profile": str(tmp_path / "item_profile.csv"),
        }
    )
    dfs = {
        "users": pd.read_csv(cfg["paths"]["users_clean"]),
        "items": pd.read_csv(cfg["paths"]["items_clean"]),
        "ratings": pd.read_csv(cfg["paths"]["ratings_clean"]),
    }
    user_profile = build_user_profile(dfs, cfg)
    item_profile = build_item_profile(dfs, cfg)

    assert len(user_profile) == len(dfs["users"])
    assert user_profile["rating_count"].sum() == len(dfs["ratings"])
    assert len(item_profile) == len(dfs["items"])
    assert item_profile["tag_count"].max() > 0
