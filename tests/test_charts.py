"""功能 13、14 的测试：四张图表都能正常落盘。"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from charts import (
    plot_matrix_heatmap,
    plot_rating_distribution,
    plot_route_compare,
    plot_top_categories,
)

COLUMNS = {
    "items": {"id": "item_id", "title": "title", "category": "category",
              "price_orig": "price_orig", "tags": "tags", "published_at": "published_at"},
    "ratings": {"id": "rating_id", "user": "user_id", "item": "item_id",
                "score": "rating", "behavior": "behavior", "created_at": "created_at"},
}


def make_cfg(tmp_path: Path) -> dict:
    return {"paths": {"figures_dir": str(tmp_path / "figures")}, "columns": COLUMNS}


def assert_png(path: str):
    p = Path(path)
    assert p.exists()
    assert p.suffix == ".png"
    assert p.stat().st_size > 100


def test_plot_rating_distribution(tmp_path):
    ratings = pd.DataFrame({"rating": [1, 1, 2, 3, 4, 5, 5, 5]})
    assert_png(plot_rating_distribution(ratings, make_cfg(tmp_path)))


def test_plot_top_categories(tmp_path):
    items = pd.DataFrame({"category": ["图书"] * 6 + ["数码"] * 3 + ["生活"] * 1})
    assert_png(plot_top_categories(items, make_cfg(tmp_path)))


def test_plot_matrix_heatmap(tmp_path):
    matrix = pd.DataFrame(
        np.array([[5, np.nan, 3], [np.nan, 4, np.nan]]),
        index=["U1", "U2"],
        columns=["I1", "I2", "I3"],
    )
    assert_png(plot_matrix_heatmap(matrix, make_cfg(tmp_path)))


def test_plot_route_compare(tmp_path):
    content = {"hits": 42, "coverage": 0.35}
    cf = {"hits": 58, "coverage": 0.48}
    assert_png(plot_route_compare(content, cf, make_cfg(tmp_path)))


FIGURES = ROOT / "report" / "figures"
CLEAN_RATINGS = ROOT / "data" / "clean" / "ratings_clean.csv"
CLEAN_ITEMS = ROOT / "data" / "clean" / "items_clean.csv"
RATING_MATRIX = ROOT / "data" / "clean" / "rating_matrix.csv"


@pytest.mark.skipif(
    not (CLEAN_RATINGS.exists() and CLEAN_ITEMS.exists() and RATING_MATRIX.exists()),
    reason="缺少 data/clean 下的中间产物",
)
def test_charts_on_real_data(tmp_path):
    import yaml

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["paths"]["figures_dir"] = str(tmp_path / "figures")
    ratings = pd.read_csv(cfg["paths"]["ratings_clean"])
    items = pd.read_csv(cfg["paths"]["items_clean"])
    matrix = pd.read_csv(RATING_MATRIX, index_col="user_id")

    assert_png(plot_rating_distribution(ratings, cfg))
    assert_png(plot_top_categories(items, cfg))
    assert_png(plot_matrix_heatmap(matrix, cfg))
    assert_png(plot_route_compare({"hits": 100, "coverage": 0.5}, {"hits": 120, "coverage": 0.6}, cfg))
