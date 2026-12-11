"""折扣定价模块的单元测试：成色识别、三因子折扣率与现价计算。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from load import load_config
from pricing import build_prices, load_prices, parse_condition, save_prices


@pytest.fixture(scope="module")
def cfg() -> dict:
    return load_config(ROOT / "config.yaml")


def make_items(rows: list[dict]) -> pd.DataFrame:
    base = {"price_orig": 100.0, "tags": "", "published_at": "2026-09-01 12:00:00"}
    return pd.DataFrame([{**base, **row} for row in rows])


def test_parse_condition_by_title_and_tags(cfg):
    factors = cfg["pricing"]["condition_factors"]
    assert parse_condition("羽毛球拍 李宁 九成新", "可小刀", factors) == "九成新"
    assert parse_condition("短款棉服 几乎全新", "包邮", factors) == "几乎全新"
    assert parse_condition("耳机", "未拆封；包邮", factors) == "未拆封"
    # 同时出现多个成色时，按配置顺序取更「新」的那个
    assert parse_condition("九成新 台灯", "全新；几乎全新", factors) == "几乎全新"
    assert parse_condition("充电宝", "包邮", factors) == "未知"


def test_condition_factor_ordering(cfg):
    prices = build_prices(
        make_items(
            [
                {"item_id": "A", "title": "耳机 未拆封", "category": "数码",
                 "tags": "未拆封", "used_months": "0", "bought_at": "2026-09-01"},
                {"item_id": "B", "title": "台灯 几乎全新", "category": "生活",
                 "tags": "几乎全新", "used_months": "0", "bought_at": "2026-09-01"},
                {"item_id": "C", "title": "台灯 九成新", "category": "生活",
                 "tags": "九成新", "used_months": "0", "bought_at": "2026-09-01"},
                {"item_id": "D", "title": "台灯", "category": "生活",
                 "tags": "包邮", "used_months": "0", "bought_at": "2026-09-01"},
            ]
        ),
        cfg,
    ).set_index("item_id")

    assert prices.loc["A", "discount_rate"] > prices.loc["B", "discount_rate"]
    assert prices.loc["B", "discount_rate"] > prices.loc["C", "discount_rate"]
    assert prices.loc["C", "discount_rate"] > prices.loc["D", "discount_rate"]


def test_usage_and_age_factors_lower_discount(cfg):
    prices = build_prices(
        make_items(
            [
                {"item_id": "U0", "title": "台灯 九成新", "category": "生活",
                 "tags": "九成新", "used_months": "0", "bought_at": "2026-09-01"},
                {"item_id": "U12", "title": "台灯 九成新", "category": "生活",
                 "tags": "九成新", "used_months": "12", "bought_at": "2026-09-01"},
                {"item_id": "U24", "title": "台灯 九成新", "category": "生活",
                 "tags": "九成新", "used_months": "24", "bought_at": "2026-09-01"},
                {"item_id": "OLD", "title": "台灯 九成新", "category": "生活",
                 "tags": "九成新", "used_months": "0", "bought_at": "2022-01-01"},
            ]
        ),
        cfg,
    ).set_index("item_id")

    # 使用越久折扣越深
    assert prices.loc["U0", "discount_rate"] > prices.loc["U12", "discount_rate"]
    assert prices.loc["U12", "discount_rate"] > prices.loc["U24", "discount_rate"]
    # 购买时间越久折扣越深
    assert prices.loc["U0", "discount_rate"] > prices.loc["OLD", "discount_rate"]
    assert prices.loc["OLD", "age_factor"] < prices.loc["U0", "age_factor"]


def test_price_current_is_original_times_discount(cfg):
    prices = build_prices(
        make_items(
            [
                {"item_id": "P1", "title": "外套 九成新", "category": "服饰",
                 "tags": "九成新", "used_months": "6", "bought_at": "2025-10-01",
                 "price_orig": 199.0},
                {"item_id": "P2", "title": "考研书", "category": "图书",
                 "tags": "考研", "used_months": "3", "bought_at": "2026-06-01",
                 "price_orig": 45.5},
            ]
        ),
        cfg,
    )

    for row in prices.itertuples(index=False):
        assert row.price_current == pytest.approx(round(row.price_orig * row.discount_rate, 2))
        assert row.discount_rate == pytest.approx(
            row.condition_factor * row.usage_factor * row.age_factor, abs=1e-4
        )
        assert (
            cfg["pricing"]["min_discount"] - 1e-4
            <= row.discount_rate
            <= cfg["pricing"]["max_discount"] + 1e-4
        )
        assert row.price_current >= cfg["pricing"]["min_price"]


def test_discount_clamped_for_extreme_inputs(cfg):
    extreme = make_items(
        [
            {"item_id": "X1", "title": "台灯 七成新", "category": "生活",
             "tags": "七成新", "used_months": "200", "bought_at": "1999-01-01"},
            {"item_id": "X2", "title": "耳机 未拆封", "category": "数码",
             "tags": "未拆封", "used_months": "0", "bought_at": "2026-09-30"},
        ]
    )
    # 下限：把 min_discount 抬高到高于理论值，验证确实被夹住
    low_cfg = {**cfg, "pricing": {**cfg["pricing"], "min_discount": 0.60}}
    low = build_prices(extreme, low_cfg).set_index("item_id")
    assert low.loc["X1", "discount_rate"] == pytest.approx(0.60)

    # 上限：把 max_discount 压低，验证不会超过上限
    high_cfg = {**cfg, "pricing": {**cfg["pricing"], "max_discount": 0.90}}
    high = build_prices(extreme, high_cfg).set_index("item_id")
    assert high.loc["X2", "discount_rate"] == pytest.approx(0.90)


def test_missing_bought_at_falls_back_to_published_at(cfg):
    prices = build_prices(
        make_items(
            [
                {"item_id": "M1", "title": "台灯 九成新", "category": "生活",
                 "tags": "九成新", "used_months": "6", "bought_at": "",
                 "published_at": "2026-09-01 12:00:00"},
                {"item_id": "M2", "title": "台灯 九成新", "category": "生活",
                 "tags": "九成新", "used_months": "6", "bought_at": "2024-01-01"},
            ]
        ),
        cfg,
    ).set_index("item_id")

    # 购买时间无法解析时退回上架时间，不会得到极端折扣
    assert prices.loc["M1", "age_months"] < prices.loc["M2", "age_months"]
    assert prices.loc["M1", "discount_rate"] > prices.loc["M2", "discount_rate"]


def test_empty_items_returns_empty_frame(cfg):
    empty = pd.DataFrame(
        columns=["item_id", "title", "category", "price_orig", "tags", "published_at"]
    )
    result = build_prices(empty, cfg)
    assert result.empty
    assert "price_current" in result.columns


def test_save_and_load_prices_roundtrip(cfg, tmp_path):
    prices = build_prices(
        make_items(
            [{"item_id": "S1", "title": "台灯 九成新", "category": "生活",
              "tags": "九成新", "used_months": "6", "bought_at": "2025-10-01"}]
        ),
        cfg,
    )
    target = {"paths": {"item_price": str(tmp_path / "item_price.csv")}}
    save_prices(prices, target)

    loaded = load_prices(target)
    assert list(loaded["item_id"]) == ["S1"]
    assert loaded.loc[0, "price_current"] == pytest.approx(prices.loc[0, "price_current"])
    # 文件缺失时返回空表，Web 端可退回原价
    assert load_prices({"paths": {"item_price": str(tmp_path / "nope.csv")}}).empty
