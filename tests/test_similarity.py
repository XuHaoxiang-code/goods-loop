"""功能 7、8 的测试：用户余弦相似与 K 近邻、物品标签 Jaccard 相似。"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from similarity import item_similarity, top_k_neighbors, user_similarity


def make_cfg(tmp_path: Path) -> dict:
    return {
        "paths": {
            "user_sim": str(tmp_path / "user_sim.csv"),
            "item_sim": str(tmp_path / "item_sim.csv"),
        },
        "recommend": {"neighbor_k": 2, "similar_items": 2},
    }


def make_matrix() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "I1": [5.0, 4.0, 1.0, np.nan],
            "I2": [3.0, 4.0, np.nan, 2.0],
            "I3": [np.nan, 2.0, 5.0, 2.0],
        },
        index=pd.Index(["U1", "U2", "U3", "U4"], name="user_id"),
    )


def test_top_k_neighbors_excludes_self_and_sorts():
    sim = np.array(
        [
            [1.0, 0.5, 0.9],
            [0.5, 1.0, 0.2],
            [0.9, 0.2, 1.0],
        ]
    )
    assert top_k_neighbors(sim, 1).tolist() == [[2], [0], [0]]
    assert top_k_neighbors(sim, 99).shape == (3, 2)
    assert top_k_neighbors(np.array([[1.0]]), 5).shape == (1, 0)


def test_user_similarity_values_and_neighbors(tmp_path):
    cfg = make_cfg(tmp_path)
    result = user_similarity(make_matrix(), cfg)

    assert list(result.columns) == ["user_id", "neighbor_id", "similarity"]
    assert result["similarity"].notna().all()
    assert not (result["user_id"] == result["neighbor_id"]).any()

    # 每个用户最多 K=2 条，且按相似度降序
    assert result.groupby("user_id").size().max() == 2
    for _, group in result.groupby("user_id"):
        assert group["similarity"].is_monotonic_decreasing

    top = result[result["user_id"] == "U1"].reset_index(drop=True)
    assert top.loc[0, "neighbor_id"] == "U2"
    # U1=[5,3,0] 与 U2=[4,4,2] 的余弦 = 32 / (√34 × 6)
    assert top.loc[0, "similarity"] == pytest.approx(32 / (np.sqrt(34) * 6), abs=1e-4)
    assert Path(cfg["paths"]["user_sim"]).exists()


def test_user_similarity_is_symmetric_and_no_nan(tmp_path):
    result = user_similarity(make_matrix(), make_cfg(tmp_path))
    pairs = {(row.user_id, row.neighbor_id): row.similarity for row in result.itertuples()}
    for (a, b), value in pairs.items():
        if (b, a) in pairs:
            assert value == pytest.approx(pairs[(b, a)])
        assert 0.0 <= value <= 1.0


def test_item_similarity_jaccard(tmp_path):
    cfg = make_cfg(tmp_path)
    tags = pd.DataFrame(
        {
            "item_id": ["I1", "I1", "I2", "I3", "I3", "I4"],
            "tag": ["考研", "图书", "考研", "图书", "生活", "生活"],
        }
    )
    result = item_similarity(tags, cfg)

    by_item = result.groupby("item_id")["similar_item_id"].apply(list).to_dict()
    assert by_item["I1"] == ["I2", "I3"]  # 0.5 在前，0.3333 在后
    assert by_item["I3"][0] == "I4"

    value = result.set_index(["item_id", "similar_item_id"]).loc[("I1", "I2"), "similarity"]
    assert value == pytest.approx(0.5)
    value = result.set_index(["item_id", "similar_item_id"]).loc[("I1", "I3"), "similarity"]
    assert value == pytest.approx(1 / 3, abs=1e-4)
    assert (result["similarity"] > 0).all()
    assert not (result["item_id"] == result["similar_item_id"]).any()
    assert Path(cfg["paths"]["item_sim"]).exists()


MATRIX_PATH = ROOT / "data" / "clean" / "rating_matrix.csv"
TAGS_PATH = ROOT / "data" / "clean" / "item_tags.csv"


@pytest.mark.skipif(
    not (MATRIX_PATH.exists() and TAGS_PATH.exists()), reason="缺少 data/clean 下的中间产物"
)
def test_similarity_on_real_data(tmp_path):
    import yaml

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["paths"].update(
        {
            "user_sim": str(tmp_path / "user_sim.csv"),
            "item_sim": str(tmp_path / "item_sim.csv"),
        }
    )
    matrix = pd.read_csv(MATRIX_PATH, index_col="user_id")
    tags = pd.read_csv(TAGS_PATH, dtype={"item_id": str, "tag": str})

    users = user_similarity(matrix, cfg)
    k = min(cfg["recommend"]["neighbor_k"], len(matrix) - 1)
    assert len(users) == len(matrix) * k
    assert users["similarity"].notna().all()
    assert users["similarity"].between(0, 1).all()

    items = item_similarity(tags, cfg)
    assert items.groupby("item_id").size().max() <= cfg["recommend"]["similar_items"]
    assert items["similarity"].between(0, 1).all()
