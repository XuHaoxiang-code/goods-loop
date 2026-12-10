"""功能 1：读取原始数据（users / items / ratings）。

所有路径与列名都来自 config.yaml，避免硬编码。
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
    """读取三张原始表，并统一列名。

    返回 {"users": DataFrame, "items": DataFrame, "ratings": DataFrame}
    """
    raise NotImplementedError("功能 1：读取 users.csv / items.csv / ratings.csv，待实现")
