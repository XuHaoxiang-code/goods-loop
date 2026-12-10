"""功能 10、11 的测试：协同过滤与冷启动兜底。"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from usercf import build_cf_topn, build_fallback, recommend_by_usercf, recommend_fallback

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
        "paths": {"cf_topn": str(tmp_path / "cf_topn.csv")},
        "columns": COLUMNS,
        "recommend": {"top_n": 2, "high_score": 4, "cold_start_threshold": 3},
    }


def make_matrix() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "I1": [5.0, 4.0, np.nan],
            "I2": [3.0, np.nan, 2.0],
            "I3": [np.nan, 5.0, 4.0],
            "I4": [np.nan, np.nan, 5.0],
        },
        index=pd.Index(["U1", "U2", "U3"], name="user_id"),
    )


def make_sims() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "user_id": ["U1", "U1", "U2"],
            "neighbor_id": ["U2", "U3", "U3"],
            "similarity": [0.9, 0.4, 0.5],
        }
    )


def make_dfs() -> dict[str, pd.DataFrame]:
    users = pd.DataFrame(
        {
            "user_id": ["U1", "U2", "U3"],
            "name": ["甲", "乙", "丙"],
            "dorm_building": ["1栋", "1栋", "2栋"],
        }
    )
    items = pd.DataFrame({"item_id": ["I1", "I2", "I3", "I4"], "title": ["a", "b", "c", "d"]})
    ratings = pd.DataFrame(
        {
            "rating_id": [1, 2, 3, 4, 5],
            "user_id": ["U1", "U2", "U2", "U3", "U3"],
            "item_id": ["I1", "I1", "I2", "I2", "I3"],
            "rating": [5, 4, 5, 4, 5],
        }
    )
    return {"users": users, "items": items, "ratings": ratings}


def test_recommend_by_usercf_weighted_by_similarity(tmp_path):
    result = recommend_by_usercf("U1", make_matrix(), make_sims(), make_cfg(tmp_path))
    result = result.set_index("item_id")

    # I1 已评分被剔除；I3: 0.9×5 + 0.4×4 = 6.1；I4: 0.4×5 = 2.0
    assert list(result.index) == ["I3", "I4"]
    assert result.loc["I3", "score"] == pytest.approx(6.1)
    assert result.loc["I3", "support_count"] == 2
    assert result.loc["I4", "score"] == pytest.approx(2.0)


def test_recommend_by_usercf_unknown_user_returns_empty(tmp_path):
    result = recommend_by_usercf("U9", make_matrix(), make_sims(), make_cfg(tmp_path))
    assert result.empty


def test_build_cf_topn_writes_csv(tmp_path):
    cfg = make_cfg(tmp_path)
    dfs = {"users": make_dfs()["users"], "rating_matrix": make_matrix(), "user_sim": make_sims()}
    result = build_cf_topn(dfs, cfg)

    assert set(result["user_id"]) == {"U1", "U2"}
    assert result.groupby("user_id").size().max() <= cfg["recommend"]["top_n"]
    assert result.groupby("user_id")["rank"].apply(list).to_dict() == {
        "U1": [1, 2],
        "U2": [1],
    }
    assert Path(cfg["paths"]["cf_topn"]).exists()


def test_recommend_fallback_prefers_same_dorm(tmp_path):
    result = recommend_fallback("U1", make_dfs(), make_cfg(tmp_path)).set_index("item_id")

    # U1 已评 I1；I2 同宿舍楼 1 人高分、全平台 2 人高分，排在 I3 前
    assert list(result.index) == ["I2", "I3"]
    assert result.loc["I2", "dorm_support"] == 1
    assert result.loc["I2", "global_support"] == 2
    assert result.loc["I2", "score"] == 102
    assert result.loc["I2", "strategy"] == "popular"


def test_build_fallback_only_cold_users(tmp_path):
    dfs = make_dfs()
    cfg = make_cfg(tmp_path)
    # 给 U3 补到 3 条评分，使其不再是新用户
    dfs["ratings"] = pd.concat(
        [
            dfs["ratings"],
            pd.DataFrame(
                {"rating_id": [6], "user_id": ["U3"], "item_id": ["I4"], "rating": [3]}
            ),
        ],
        ignore_index=True,
    )
    result = build_fallback(dfs, cfg)
    assert set(result["user_id"]) == {"U1", "U2"}


CF_PATH = ROOT / "data" / "clean" / "cf_topn.csv"
SIM_PATH = ROOT / "data" / "clean" / "user_sim.csv"
MATRIX_PATH = ROOT / "data" / "clean" / "rating_matrix.csv"


@pytest.mark.skipif(
    not (CF_PATH.exists() and SIM_PATH.exists() and MATRIX_PATH.exists()),
    reason="缺少 data/clean 下的中间产物",
)
def test_usercf_on_real_data(tmp_path):
    import yaml

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["paths"]["cf_topn"] = str(tmp_path / "cf_topn.csv")
    dfs = {
        "users": pd.read_csv(cfg["paths"]["users_clean"]),
        "rating_matrix": pd.read_csv(MATRIX_PATH, index_col="user_id"),
        "user_sim": pd.read_csv(SIM_PATH),
    }
    top = build_cf_topn(dfs, cfg)

    assert top["score"].gt(0).all()
    assert (top.groupby("user_id").size() <= cfg["recommend"]["top_n"]).all()
    # 推荐结果不能是该用户在训练集中已评过分的物品。
    # rating_matrix 由训练集构建，推荐器排除的正是 matrix 里的已评物品
    # （recommend_by_usercf 用 matrix.loc[user].dropna().index 判定）；
    # 测试集留出的那一条允许被命中——这正是评估召回率的目标，不能排除。
    # 注意：不能用 mat.stack().index，新版 pandas 的 stack 不再丢弃 NaN。
    mat = dfs["rating_matrix"]
    train_pairs = {(u, i) for u in mat.index for i in mat.loc[u].dropna().index}
    assert not any(pair in train_pairs for pair in zip(top["user_id"], top["item_id"]))
