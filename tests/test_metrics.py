"""功能 15、16、17 的测试：切分、指标与双路对比。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from metrics import evaluate, split_train_test, write_compare

COLUMNS = {
    "items": {"id": "item_id", "title": "title", "category": "category",
              "price_orig": "price_orig", "tags": "tags", "published_at": "published_at"},
    "ratings": {"id": "rating_id", "user": "user_id", "item": "item_id",
                "score": "rating", "behavior": "behavior", "created_at": "created_at"},
}


def make_cfg(tmp_path: Path) -> dict:
    return {
        "paths": {
            "train": str(tmp_path / "train.csv"),
            "test": str(tmp_path / "test.csv"),
            "metrics_csv": str(tmp_path / "metrics.csv"),
            "compare_md": str(tmp_path / "compare.md"),
        },
        "columns": COLUMNS,
        "recommend": {"high_score": 4},
        "split": {"seed": 42},
    }


def make_ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "rating_id": [1, 2, 3, 4, 5, 6, 7],
            "user_id": ["U1", "U1", "U1", "U2", "U2", "U3", "U3"],
            "item_id": ["I1", "I2", "I3", "I4", "I5", "I6", "I7"],
            "rating": [5, 4, 2, 5, 5, 3, 2],
        }
    )


def test_split_train_test_holds_one_high_per_user(tmp_path):
    cfg = make_cfg(tmp_path)
    ratings = make_ratings()
    train, test = split_train_test(ratings, cfg)

    assert (test["rating"] >= 4).all()
    assert test["user_id"].is_unique  # 每个用户最多 1 条测试记录
    assert set(test["user_id"]) == {"U1", "U2"}  # U3 没有高分记录，不进测试集
    # 训练集与测试集不重叠，且合起来等于原始数据
    assert len(train) + len(test) == len(ratings)
    assert set(train.index).isdisjoint(set(test.index))
    assert Path(cfg["paths"]["train"]).exists()
    assert Path(cfg["paths"]["test"]).exists()


def test_split_is_deterministic_with_seed(tmp_path):
    cfg = make_cfg(tmp_path)
    ratings = make_ratings()
    _, test1 = split_train_test(ratings, cfg)
    _, test2 = split_train_test(ratings, cfg)
    assert set(test1["rating_id"]) == set(test2["rating_id"])


def test_evaluate_precision_recall_coverage(tmp_path):
    cfg = make_cfg(tmp_path)
    test = pd.DataFrame({"user_id": ["U1", "U2"], "item_id": ["I1", "I4"]})
    recs = pd.DataFrame(
        {"user_id": ["U1", "U1", "U1", "U2", "U2"], "item_id": ["I1", "I2", "I3", "I2", "I3"]}
    )
    items = pd.DataFrame({"item_id": ["I1", "I2", "I3", "I4", "I5"]})

    metrics = evaluate(recs, test, cfg, items)
    # U1 命中 I1：precision 1/3，recall 1；U2 未命中：precision 0，recall 0
    assert metrics["hits"] == 1
    assert metrics["precision"] == pytest.approx(1 / 6, abs=1e-4)
    assert metrics["recall"] == pytest.approx(0.5)
    # 推荐过 I1/I2/I3 共 3 件，全库 5 件
    assert metrics["coverage"] == pytest.approx(0.6)
    assert metrics["evaluated_users"] == 2


def test_write_metrics_and_compare(tmp_path):
    cfg = make_cfg(tmp_path)
    content = {"hits": 30, "precision": 0.12, "recall": 0.30, "coverage": 0.05, "evaluated_users": 100}
    cf = {"hits": 40, "precision": 0.16, "recall": 0.40, "coverage": 0.08, "evaluated_users": 100}

    path = write_compare(content, cf, cfg)
    text = Path(path).read_text(encoding="utf-8")

    assert Path(cfg["paths"]["metrics_csv"]).exists()
    metrics_df = pd.read_csv(cfg["paths"]["metrics_csv"])
    assert len(metrics_df) == 2
    assert set(metrics_df["method"]) == {"content", "usercf"}

    # 至少 3 行中文结论（形如 "1. ..."）
    conclusion_lines = [
        ln for ln in text.splitlines()
        if len(ln) >= 2 and ln[0].isdigit() and ln[1] == "."
    ]
    assert len(conclusion_lines) >= 3
    assert "内容推荐" in text and "协同过滤" in text
    assert "| 方法 |" in text


def test_evaluate_empty_returns_zeros(tmp_path):
    cfg = make_cfg(tmp_path)
    assert evaluate(pd.DataFrame(), pd.DataFrame(), cfg)["precision"] == 0.0


CLEAN = ROOT / "data" / "clean" / "ratings_clean.csv"
ITEMS = ROOT / "data" / "clean" / "items_clean.csv"
CONTENT = ROOT / "data" / "clean" / "content_topn.csv"
CF = ROOT / "data" / "clean" / "cf_topn.csv"


@pytest.mark.skipif(
    not all(p.exists() for p in (CLEAN, ITEMS, CONTENT, CF)),
    reason="缺少 data/clean 下的中间产物",
)
def test_metrics_on_real_data(tmp_path):
    import yaml

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["paths"].update(
        {
            "train": str(tmp_path / "train.csv"),
            "test": str(tmp_path / "test.csv"),
            "metrics_csv": str(tmp_path / "metrics.csv"),
            "compare_md": str(tmp_path / "compare.md"),
        }
    )
    ratings = pd.read_csv(CLEAN)
    train, test = split_train_test(ratings, cfg)

    assert len(train) + len(test) == len(ratings)
    assert (test["rating"] >= 4).all()

    items = pd.read_csv(ITEMS)
    content = evaluate(pd.read_csv(CONTENT), test, cfg, items)
    cf = evaluate(pd.read_csv(CF), test, cfg, items)
    for m in (content, cf):
        assert 0 <= m["precision"] <= 1
        assert 0 <= m["recall"] <= 1
        assert 0 < m["coverage"] <= 1
    write_compare(content, cf, cfg)
