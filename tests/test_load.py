"""功能 1 的测试：原始数据导入。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from load import load_config, load_raw, parse_datetime

RAW_FILES = ("users.csv", "items.csv", "ratings.csv")
HAS_RAW = all((ROOT / "data" / "raw" / name).exists() for name in RAW_FILES)


def test_load_config_reads_columns_and_params():
    cfg = load_config(ROOT / "config.yaml")
    assert cfg["columns"]["users"]["id"] == "user_id"
    assert cfg["columns"]["ratings"]["score"] == "rating"
    assert cfg["recommend"]["top_n"] == 30
    assert cfg["recommend"]["neighbor_k"] == 20


@pytest.mark.skipif(not HAS_RAW, reason="data/raw 下缺少原始数据文件")
def test_load_raw_returns_three_tables(monkeypatch):
    monkeypatch.chdir(ROOT)
    dfs = load_raw(load_config())

    assert set(dfs) == {"users", "items", "ratings"}
    assert all(isinstance(df, pd.DataFrame) and not df.empty for df in dfs.values())
    assert list(dfs["users"].columns) == ["user_id", "name", "college", "dorm_building", "grade"]
    assert list(dfs["items"].columns) == [
        "item_id",
        "title",
        "category",
        "price_orig",
        "tags",
        "published_at",
        "bought_at",
        "used_months",
    ]
    assert list(dfs["ratings"].columns) == [
        "rating_id",
        "user_id",
        "item_id",
        "rating",
        "behavior",
        "created_at",
    ]
    # 原始数据以字符串读入，便于后续统计脏值
    assert all(str(dtype) == "str" or str(dtype) == "object" for dtype in dfs["ratings"].dtypes)


def test_load_raw_missing_file_raises(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = {
        "paths": {
            "users_raw": "no_such/users.csv",
            "items_raw": "no_such/items.csv",
            "ratings_raw": "no_such/ratings.csv",
        }
    }
    with pytest.raises(FileNotFoundError, match="找不到原始数据文件"):
        load_raw(cfg)


def test_parse_datetime_supports_multiple_formats():
    parsed = parse_datetime(pd.Series(["2026-09-01 10:00:00", "2026年9月3日", "unknown"]))
    assert parsed.iloc[0] == pd.Timestamp("2026-09-01 10:00:00")
    assert parsed.iloc[1] == pd.Timestamp("2026-09-03")
    assert pd.isna(parsed.iloc[2])
