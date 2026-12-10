"""功能 1：原始数据导入。

读取 config.yaml 与 data/raw 下的三张表，打印行列数、列名、列类型与前几行。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml


def load_config(path: str | Path = "config.yaml") -> dict:
    """读取配置文件，返回配置字典。"""
    with Path(path).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_raw(cfg: dict) -> dict[str, pd.DataFrame]:
    """读取 users / items / ratings 三张原始表。

    以字符串方式读入，避免评分、ID 等脏值被自动强转，
    类型问题统一交给功能 2 统计、功能 3 处理。
    """
    paths = cfg["paths"]
    sources = {
        "users": paths["users_raw"],
        "items": paths["items_raw"],
        "ratings": paths["ratings_raw"],
    }
    dfs: dict[str, pd.DataFrame] = {}
    for name, raw_path in sources.items():
        path = Path(raw_path)
        if not path.exists():
            raise FileNotFoundError(f"找不到原始数据文件：{path}，请先把数据放入 data/raw/")
        dfs[name] = pd.read_csv(path, dtype=str, encoding="utf-8")
    return dfs


def summarize(dfs: dict[str, pd.DataFrame]) -> None:
    """打印每张表的行列数、列名、列类型与 head(5)，作为功能 1 的验收证据。"""
    for name, df in dfs.items():
        print(f"\n{'=' * 60}")
        print(f"{name}.csv：{df.shape[0]} 行 × {df.shape[1]} 列")
        print(f"列名：{list(df.columns)}")
        print("列类型与空值数：")
        info = pd.DataFrame({"dtype": df.dtypes.astype(str), "缺失数": df.isna().sum()})
        print(info)
        print("前 5 行：")
        print(df.head(5).to_string(index=False))


def parse_datetime(series: pd.Series) -> pd.Series:
    """解析多种日期写法（含中文年月日），无法解析的返回 NaT。"""
    text = series.astype(str).str.strip()
    parsed = pd.to_datetime(text, errors="coerce", format="mixed")
    mask = parsed.isna() & text.notna()
    if mask.any():
        cn_text = (
            text[mask]
            .str.replace("年", "-", regex=False)
            .str.replace("月", "-", regex=False)
            .str.replace("日", "", regex=False)
        )
        parsed.loc[mask] = pd.to_datetime(cn_text, errors="coerce", format="mixed")
    return parsed


if __name__ == "__main__":
    # 功能 1 自测入口：uv run python src/load.py
    summarize(load_raw(load_config()))
