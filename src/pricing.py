"""折扣定价：按「物品成色 + 已使用时长 + 购买时间」计算折扣率与现价。

规则（全部参数来自 config.yaml 的 pricing 段）：
    折扣率 = 成色系数 × 使用时长系数 × 购买时间系数（再夹在 min/max_discount 之间）
    现价   = 原价 × 折扣率，保留两位小数，且不低于 min_price

产物：data/clean/item_price.csv，供 Web 展示现价、购物车与下单结算使用。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from load import load_config, parse_datetime


def parse_condition(title: str, tags: str, factors: dict) -> str:
    """从「标题 + 标签」里识别成色，按配置顺序匹配，未命中返回「未知」。"""
    text = f"{title or ''}；{tags or ''}"
    for condition in factors:
        if condition != "未知" and condition in text:
            return condition
    return "未知"


def _step_factor(months: float, steps: list, default: float) -> float:
    """按 [上限月数, 系数] 顺序取第一个满足的系数。"""
    for limit, factor in steps:
        if months <= float(limit):
            return float(factor)
    return default


def _months_between(start: pd.Series, end: pd.Series) -> pd.Series:
    """按自然月差计算两个日期序列之间的月数（不足一月按 0 计）。"""
    years = end.dt.year - start.dt.year
    months = end.dt.month - start.dt.month
    return (years * 12 + months).astype("float")


def build_prices(items: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """为每件物品计算成色、使用时长、购买时间三项系数与现价。"""
    pricing = cfg["pricing"]
    cols = cfg["columns"]["items"]
    factors = pricing["condition_factors"]
    min_discount = float(pricing.get("min_discount", 0.35))
    max_discount = float(pricing.get("max_discount", 0.96))
    min_price = float(pricing.get("min_price", 0.5))

    df = items.copy()
    if df.empty:
        return pd.DataFrame(
            columns=["item_id", "title", "category", "price_orig", "tags", "condition",
                     "used_months", "bought_at", "age_months", "condition_factor",
                     "usage_factor", "age_factor", "discount_rate", "price_current"]
        )
    df["condition"] = [
        parse_condition(title, tags, factors)
        for title, tags in zip(df[cols["title"]], df[cols["tags"]], strict=True)
    ]
    df["condition_factor"] = df["condition"].map(lambda c: float(factors.get(c, factors["未知"])))

    # 已使用月数：缺失或非法按 0 计
    if cols.get("used_months") in df.columns:
        used = pd.to_numeric(df[cols["used_months"]], errors="coerce")
    else:
        used = pd.Series([np.nan] * len(df))
    used = used.fillna(0).clip(lower=0)
    df["used_months"] = used.astype(int)
    df["usage_factor"] = used.map(lambda m: _step_factor(float(m), pricing["usage_steps"], 0.80))

    # 购买至今月数：优先按 bought_at，缺失时退回 published_at，仍缺失按 12 个月处理
    reference = pd.Timestamp(pricing.get("reference_date") or pd.Timestamp.today())
    if cols.get("bought_at") in df.columns:
        bought = parse_datetime(df[cols["bought_at"]])
        df["bought_at"] = df[cols["bought_at"]]
    else:
        bought = pd.Series([pd.NaT] * len(df))
        df["bought_at"] = ""
    if cols.get("published_at") in df.columns:
        bought = bought.fillna(parse_datetime(df[cols["published_at"]]))
    end = pd.Series([reference] * len(df), dtype="datetime64[ns]")
    age_months = _months_between(bought, end).fillna(12).clip(lower=0)
    df["age_months"] = age_months.astype(int)
    df["age_factor"] = age_months.map(
        lambda m: _step_factor(float(m), pricing["age_steps"], 0.90)
    )

    discount = (df["condition_factor"] * df["usage_factor"] * df["age_factor"]).clip(
        lower=min_discount, upper=max_discount
    )
    df["discount_rate"] = discount.round(4)
    price_orig = pd.to_numeric(df[cols["price_orig"]], errors="coerce").fillna(0.0)
    df["price_current"] = (price_orig * df["discount_rate"]).round(2).clip(lower=min_price)

    keep = [
        cols["id"], cols["title"], cols["category"], cols["price_orig"], cols["tags"],
        "condition", "used_months", "bought_at", "age_months",
        "condition_factor", "usage_factor", "age_factor", "discount_rate", "price_current",
    ]
    df = df[keep].rename(columns={cols["id"]: "item_id", cols["price_orig"]: "price_orig"})
    return df.reset_index(drop=True)


def save_prices(prices: pd.DataFrame, cfg: dict) -> None:
    """把定价结果写入 data/clean/item_price.csv。"""
    out = Path(cfg["paths"]["item_price"])
    out.parent.mkdir(parents=True, exist_ok=True)
    prices.to_csv(out, index=False, encoding="utf-8")
    avg_rate = prices["discount_rate"].mean()
    print(
        f"折扣定价：{len(prices)} 件物品，平均折扣 {avg_rate:.2%}，"
        f"现价区间 {prices['price_current'].min():.2f}-{prices['price_current'].max():.2f} 元 "
        f"→ {out}"
    )


def load_prices(cfg: dict) -> pd.DataFrame:
    """读取已生成的定价表；文件不存在时返回空表（Web 端退回原价）。"""
    empty = pd.DataFrame(
        columns=["item_id", "price_current", "discount_rate", "condition",
                 "used_months", "bought_at", "condition_factor",
                 "usage_factor", "age_factor"]
    )
    raw_path = cfg.get("paths", {}).get("item_price")
    if not raw_path:
        return empty
    path = Path(raw_path)
    if not path.is_file():
        return empty
    return pd.read_csv(path, dtype={"item_id": str})


if __name__ == "__main__":
    # 自测入口：uv run python src/pricing.py（需先有 data/clean/items_clean.csv）
    config = load_config()
    frame = pd.read_csv(config["paths"]["items_clean"], dtype={"item_id": str})
    result = build_prices(frame, config)
    save_prices(result, config)
    print(result.head(5).to_string(index=False))
    print("成色分布：", np.round(result["condition"].value_counts(normalize=True), 3).to_dict())
