"""功能 12 的测试：双路合并与推荐理由。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from merge import merge_recommendations


def make_cfg(tmp_path: Path) -> dict:
    return {
        "paths": {"recommendations": str(tmp_path / "recommendations.csv")},
        "recommend": {"top_n": 3},
    }


def make_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    content = pd.DataFrame(
        {
            "user_id": ["U1", "U1"],
            "item_id": ["I1", "I4"],
            "score": [2.0, 1.0],
            "source_item_id": ["I7", "I8"],
            "source_title": ["书1", "书2"],
            "source_rating": [5, 4],
            "rank": [1, 2],
        }
    )
    cf = pd.DataFrame(
        {
            "user_id": ["U1", "U1"],
            "item_id": ["I1", "I9"],
            "score": [4.0, 2.0],
            "support_count": [3, 2],
            "rank": [1, 2],
        }
    )
    fallback = pd.DataFrame(
        {
            "user_id": ["U2"],
            "item_id": ["I5"],
            "score": [501],
            "strategy": ["popular"],
            "dorm_support": [5],
            "global_support": [1],
            "rank": [1],
        }
    )
    return content, cf, fallback


def test_merge_methods_scores_and_ranks(tmp_path):
    content, cf, fallback = make_inputs()
    cfg = make_cfg(tmp_path)
    result = merge_recommendations(content, cf, fallback, cfg)

    u1 = result[result["user_id"] == "U1"].set_index("item_id")
    assert u1.loc["I1", "method"] == "both"
    assert u1.loc["I1", "score"] == pytest.approx(2.0)
    assert u1.loc["I4", "method"] == "content"
    assert u1.loc["I9", "method"] == "usercf"
    # 并列 0.5 分时按 item_id 排序
    assert list(u1.sort_values("rank").index) == ["I1", "I4", "I9"]
    assert u1.loc["I1", "rank"] == 1

    u2 = result[result["user_id"] == "U2"].iloc[0]
    assert u2["method"] == "popular"
    assert "宿舍楼" in u2["reason"]
    assert Path(cfg["paths"]["recommendations"]).exists()


def test_reason_mentions_concrete_facts(tmp_path):
    content, cf, fallback = make_inputs()
    result = merge_recommendations(content, cf, fallback, make_cfg(tmp_path))
    reasons = result.set_index(["user_id", "item_id"])["reason"]

    assert "书1" in reasons.loc[("U1", "I1")] and "5" in reasons.loc[("U1", "I1")]
    assert "3 位" in reasons.loc[("U1", "I1")]
    assert "书2" in reasons.loc[("U1", "I4")]
    assert "2 位" in reasons.loc[("U1", "I9")]
    assert "热门" in reasons.loc[("U2", "I5")]


def test_merge_limits_top_n(tmp_path):
    content, cf, fallback = make_inputs()
    result = merge_recommendations(content, cf, fallback, make_cfg(tmp_path))
    assert result.groupby("user_id").size().max() <= 3
    assert result.groupby("user_id")["rank"].apply(list).to_dict() == {
        "U1": [1, 2, 3],
        "U2": [1],
    }


def test_merge_caps_category_share(tmp_path):
    """单品类占比上限生效：4 条名额、50% 上限时图书最多 2 条。"""
    items = pd.DataFrame(
        {
            "item_id": ["B1", "B2", "B3", "B4", "D1", "D2"],
            "category": ["图书", "图书", "图书", "图书", "数码", "数码"],
        }
    )
    content = pd.DataFrame(
        {
            "user_id": ["U1"] * 6,
            "item_id": ["B1", "B2", "B3", "B4", "D1", "D2"],
            "score": [6.0, 5.0, 4.0, 3.0, 2.0, 1.0],
            "source_item_id": ["S1"] * 6,
            "source_title": ["参考书"] * 6,
            "source_rating": [5] * 6,
            "rank": [1, 2, 3, 4, 5, 6],
        }
    )
    cf = pd.DataFrame(
        columns=["user_id", "item_id", "score", "support_count", "rank"]
    )
    fallback = pd.DataFrame(
        columns=["user_id", "item_id", "score", "dorm_support", "rank"]
    )
    cfg = {
        "paths": {"recommendations": str(tmp_path / "recommendations.csv")},
        "recommend": {"top_n": 4, "max_category_share": 0.5},
        "columns": {"items": {"id": "item_id", "category": "category"}},
    }

    result = merge_recommendations(content, cf, fallback, cfg, items=items)

    category_of = dict(zip(items["item_id"], items["category"], strict=True))
    counts = result["item_id"].map(category_of).value_counts().to_dict()
    assert len(result) == 4
    assert counts.get("图书", 0) <= 2
    assert counts.get("数码", 0) <= 2


REC_PATH = ROOT / "data" / "clean" / "recommendations.csv"


@pytest.mark.skipif(not REC_PATH.exists(), reason="缺少 data/clean/recommendations.csv")
def test_recommendations_on_real_data():
    rec = pd.read_csv(REC_PATH)
    assert {"user_id", "item_id", "score", "method", "reason", "rank"} <= set(rec.columns)
    assert rec["method"].isin(["content", "usercf", "both", "popular"]).all()
    assert rec["reason"].notna().all()
    assert (rec.groupby("user_id").size() <= 30).all()
