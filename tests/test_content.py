"""功能 9 的测试：基于内容的推荐。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from content import build_content_topn, recommend_by_content

COLUMNS = {
    "users": {"id": "user_id", "name": "name", "college": "college",
              "dorm_building": "dorm_building", "grade": "grade"},
    "items": {"id": "item_id", "title": "title", "category": "category",
              "price_orig": "price_orig", "tags": "tags", "published_at": "published_at"},
    "ratings": {"id": "rating_id", "user": "user_id", "item": "item_id",
                "score": "rating", "behavior": "behavior", "created_at": "created_at"},
}


def make_cfg(tmp_path: Path) -> dict:
    return {
        "paths": {"content_topn": str(tmp_path / "content_topn.csv")},
        "columns": COLUMNS,
        "recommend": {"top_n": 2, "high_score": 4},
    }


def make_dfs() -> dict[str, pd.DataFrame]:
    users = pd.DataFrame({"user_id": ["U1", "U2", "U3"], "name": ["甲", "乙", "丙"]})
    items = pd.DataFrame(
        {
            "item_id": ["I1", "I2", "I3", "I4"],
            "title": ["书1", "书2", "电脑", "衣架"],
            "category": ["图书", "图书", "数码", "生活"],
        }
    )
    ratings = pd.DataFrame(
        {
            "rating_id": [1, 2, 3, 4],
            "user_id": ["U1", "U1", "U2", "U1"],
            "item_id": ["I1", "I2", "I2", "I4"],
            "rating": [5, 3, 4, 2],
        }
    )
    item_sim = pd.DataFrame(
        {
            "item_id": ["I1", "I1", "I2"],
            "similar_item_id": ["I2", "I3", "I3"],
            "similarity": [0.8, 0.4, 0.5],
        }
    )
    return {"users": users, "items": items, "ratings": ratings, "item_sim": item_sim}


def test_recommend_by_content_excludes_rated_and_weights(tmp_path):
    result = recommend_by_content("U1", make_dfs(), make_cfg(tmp_path))

    # I2 与 I1 相似但 U1 已经评过分，必须剔除；只剩 I3，得分 = 5 × 0.4
    assert list(result["item_id"]) == ["I3"]
    assert result.iloc[0]["score"] == pytest.approx(2.0)
    assert result.iloc[0]["source_item_id"] == "I1"
    assert result.iloc[0]["source_title"] == "书1"
    assert result.iloc[0]["source_rating"] == 5


def test_recommend_by_content_empty_for_cold_user(tmp_path):
    result = recommend_by_content("U3", make_dfs(), make_cfg(tmp_path))
    assert result.empty
    assert "item_id" in result.columns


def test_build_content_topn_writes_ranked_csv(tmp_path):
    cfg = make_cfg(tmp_path)
    result = build_content_topn(make_dfs(), cfg)

    assert set(result["user_id"]) == {"U1", "U2"}
    assert result.groupby("user_id")["rank"].apply(list).to_dict()["U1"] == [1]
    assert Path(cfg["paths"]["content_topn"]).exists()
    assert len(pd.read_csv(cfg["paths"]["content_topn"])) == len(result)


ITEM_SIM = ROOT / "data" / "clean" / "item_sim.csv"
RATINGS = ROOT / "data" / "clean" / "ratings_clean.csv"


@pytest.mark.skipif(
    not (ITEM_SIM.exists() and RATINGS.exists()), reason="缺少 data/clean 下的中间产物"
)
def test_content_on_real_data(tmp_path):
    import yaml

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["paths"]["content_topn"] = str(tmp_path / "content_topn.csv")
    dfs = {
        "users": pd.read_csv(cfg["paths"]["users_clean"]),
        "items": pd.read_csv(cfg["paths"]["items_clean"]),
        "ratings": pd.read_csv(cfg["paths"]["ratings_clean"]),
        "item_sim": pd.read_csv(cfg["paths"]["item_sim"]),
    }
    top = build_content_topn(dfs, cfg)

    assert (top.groupby("user_id").size() <= cfg["recommend"]["top_n"]).all()
    assert top["score"].gt(0).all()
    # 推荐结果不能是该用户已经评过分的物品
    rated = dfs["ratings"].set_index(["user_id", "item_id"]).index
    assert not pd.MultiIndex.from_frame(top[["user_id", "item_id"]]).isin(rated).any()
