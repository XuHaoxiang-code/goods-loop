"""功能 6 的测试：用户-物品评分矩阵与填充率。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from matrix import build_matrix


def make_cfg(tmp_path: Path) -> dict:
    return {
        "paths": {"rating_matrix": str(tmp_path / "rating_matrix.csv")},
        "columns": {
            "ratings": {
                "id": "rating_id",
                "user": "user_id",
                "item": "item_id",
                "score": "rating",
                "behavior": "behavior",
                "created_at": "created_at",
            }
        },
    }


def make_ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "rating_id": [1, 2, 3, 4, 5],
            "user_id": ["U1", "U1", "U1", "U2", "U2"],
            "item_id": ["I1", "I2", "I3", "I1", "I4"],
            "rating": [5.0, 4.0, 2.0, 3.0, 5.0],
            "behavior": ["成交", "收藏", "浏览", "收藏", "成交"],
            "created_at": ["2026-09-01 10:00:00"] * 5,
        }
    )


def test_build_matrix_shape_values_and_fill_rate(tmp_path):
    cfg = make_cfg(tmp_path)
    matrix, fill_rate = build_matrix(make_ratings(), cfg)

    assert matrix.shape == (2, 4)
    assert matrix.loc["U1", "I1"] == 5.0
    assert matrix.loc["U2", "I4"] == 5.0
    assert pd.isna(matrix.loc["U2", "I2"])
    # 2 个用户 × 4 件物品 = 8 格，实际有评分 5 格
    assert fill_rate == pytest.approx(5 / 8)
    assert Path(cfg["paths"]["rating_matrix"]).exists()


def test_build_matrix_keeps_all_users_and_items(tmp_path):
    ratings = make_ratings()
    users = pd.DataFrame({"user_id": ["U1", "U2", "U3"], "name": ["甲", "乙", "丙"]})
    items = pd.DataFrame(
        {"item_id": ["I1", "I2", "I3", "I4", "I5"], "title": ["a", "b", "c", "d", "e"]}
    )
    matrix, fill_rate = build_matrix(ratings, make_cfg(tmp_path))

    # 矩阵只由评分表构成，没有评分的用户/物品不会凭空出现
    assert set(matrix.index) == set(users["user_id"]) - {"U3"}
    assert set(matrix.columns) == set(items["item_id"]) - {"I5"}
    assert 0 < fill_rate < 1


def test_build_matrix_writes_csv(tmp_path):
    cfg = make_cfg(tmp_path)
    build_matrix(make_ratings(), cfg)

    saved = pd.read_csv(cfg["paths"]["rating_matrix"], index_col="user_id")
    assert saved.shape == (2, 4)
    assert saved.loc["U1", "I2"] == 4.0
    assert pd.isna(saved.loc["U1", "I4"])


CLEAN_RATINGS = ROOT / "data" / "clean" / "ratings_clean.csv"


@pytest.mark.skipif(not CLEAN_RATINGS.exists(), reason="缺少 data/clean/ratings_clean.csv")
def test_build_matrix_on_real_data(tmp_path):
    import yaml

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["paths"]["rating_matrix"] = str(tmp_path / "rating_matrix.csv")
    ratings = pd.read_csv(CLEAN_RATINGS)

    matrix, fill_rate = build_matrix(ratings, cfg)
    assert matrix.shape[0] == ratings["user_id"].nunique()
    assert matrix.shape[1] == ratings["item_id"].nunique()
    assert 0 < fill_rate < 0.5
