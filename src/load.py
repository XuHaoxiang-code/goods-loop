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
    raise NotImplementedError("功能 1：读取三张原始表，待实现")


def summarize(dfs: dict[str, pd.DataFrame]) -> None:
    """打印每张表的行列数、列名、列类型与 head(5)，作为功能 1 的验收证据。"""
    raise NotImplementedError("功能 1：打印数据概览，待实现")
