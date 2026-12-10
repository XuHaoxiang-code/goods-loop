"""功能 2 的测试：数据质量检查。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quality import check_quality, write_quality_report

RAW_FILES = ("users.csv", "items.csv", "ratings.csv")
HAS_RAW = all((ROOT / "data" / "raw" / name).exists() for name in RAW_FILES)


def make_cfg(quality_md: Path | str = "report/quality.md") -> dict:
    return {
        "paths": {"quality_md": str(quality_md)},
        "columns": {
            "users": {
                "id": "user_id",
                "name": "name",
                "college": "college",
                "dorm_building": "dorm_building",
                "grade": "grade",
            },
            "items": {
                "id": "item_id",
                "title": "title",
                "category": "category",
                "price_orig": "price_orig",
                "tags": "tags",
                "published_at": "published_at",
            },
            "ratings": {
                "id": "rating_id",
                "user": "user_id",
                "item": "item_id",
                "score": "rating",
                "behavior": "behavior",
                "created_at": "created_at",
            },
        },
        "behaviors": ["浏览", "收藏", "成交"],
        "recommend": {"min_score": 1, "max_score": 5},
    }


def make_dfs() -> dict[str, pd.DataFrame]:
    users = pd.DataFrame(
        {
            "user_id": ["U1", "U2", "U2", "U3"],
            "name": ["甲", "乙", "乙二", "丙"],
            "college": ["计算机", None, "计算机", "计算机"],
            "dorm_building": ["1栋", "2栋", "2栋", "3栋"],
            "grade": ["大一", "1", "大三", "大四"],
        }
    )
    items = pd.DataFrame(
        {
            "item_id": ["I1", "I2", "I3", "I4"],
            "title": ["t1", None, "t3", "t4"],
            "category": ["图书", "书籍", None, "数码"],
            "price_orig": ["99元", "-5", None, "10"],
            "tags": ["图书；；考研", "二手;", "x", "a；b"],
            "published_at": ["2026年9月3日", "unknown", "2026-01-01 12:00:00", "2026-02-01"],
        }
    )
    ratings = pd.DataFrame(
        {
            "rating_id": ["1", "2", "3", "4", "5", "6", "1"],
            "user_id": ["U1", "U2", "U1", "U9", "U2", "U1", "U2"],
            "item_id": ["I1", "I2", "I1", "I1", "I3", "I2", "I4"],
            "rating": ["5", "10", "3", "3", "五分", "4", "2"],
            "behavior": ["浏览", "购买", "收藏", "成交", "收藏", None, "浏览"],
            "created_at": [
                "2026-09-01 10:00:00",
                "2026/9/1 10:00",
                "2026-09-02 10:00:00",
                "2026-09-03 10:00:00",
                "2026-09-04 10:00:00",
                "unknown",
                "2026-09-05 10:00:00",
            ],
        }
    )
    return {"users": users, "items": items, "ratings": ratings}


def find_count(result: dict, section: str, issue_prefix: str, column: str | None = None) -> int:
    for item in result[section]:
        if item["issue"].startswith(issue_prefix) and (column is None or item["column"] == column):
            return item["count"]
    raise AssertionError(f"未找到质检项：{section}/{issue_prefix}/{column}")


def test_check_quality_users():
    result = check_quality(make_dfs(), make_cfg())
    assert result["sizes"]["users"] == (4, 5)
    assert find_count(result, "users", "主键重复", "user_id") == 1
    assert find_count(result, "users", "完全重复") == 0
    assert find_count(result, "users", "缺失值", "college") == 1
    assert find_count(result, "users", "写法不统一", "grade") == 1


def test_check_quality_items():
    result = check_quality(make_dfs(), make_cfg())
    assert find_count(result, "items", "缺失值", "title") == 1
    assert find_count(result, "items", "缺失值", "category") == 1
    assert find_count(result, "items", "非数值", "price_orig") == 1
    assert find_count(result, "items", "负数", "price_orig") == 1
    assert find_count(result, "items", "同义异写", "category") == 1
    assert find_count(result, "items", "空标签", "tags") == 2
    assert find_count(result, "items", "无法解析的日期", "published_at") == 1


def test_check_quality_ratings_and_cross_table():
    result = check_quality(make_dfs(), make_cfg())
    assert find_count(result, "ratings", "非数值评分", "rating") == 1
    assert find_count(result, "ratings", "越界", "rating") == 1
    assert find_count(result, "ratings", "重复记录编号", "rating_id") == 1
    assert find_count(result, "ratings", "同一用户对同一物品重复评分") == 1
    assert find_count(result, "ratings", "非法行为类型", "behavior") == 1
    assert find_count(result, "ratings", "缺失值", "behavior") == 1
    assert find_count(result, "ratings", "孤儿记录（用户不存在）", "user_id") == 1
    assert find_count(result, "ratings", "孤儿记录（物品不存在）", "item_id") == 0
    assert find_count(result, "ratings", "无法解析的日期", "created_at") == 1
    # U3 无评分、I4 有评分；孤立用户 1 个、无人评分物品 0 个
    assert find_count(result, "cross", "一条评分都没有的孤立用户") == 1
    assert find_count(result, "cross", "无人评分的物品") == 0


def test_write_quality_report_is_chinese_markdown(tmp_path):
    cfg = make_cfg(tmp_path / "quality.md")
    write_quality_report(check_quality(make_dfs(), cfg), cfg)

    text = (tmp_path / "quality.md").read_text(encoding="utf-8")
    assert "# 数据质检报告" in text
    assert "## 1. 数据规模" in text
    assert "| users | 4 | 5 |" in text
    assert "| 主键重复（重复行数） | `user_id` | 1 |" in text
    assert "## 6. 结论" in text


@pytest.mark.skipif(not HAS_RAW, reason="data/raw 下缺少原始数据文件")
def test_check_quality_on_real_data(monkeypatch):
    from load import load_config, load_raw

    monkeypatch.chdir(ROOT)
    cfg = load_config(ROOT / "config.yaml")
    dfs = load_raw(cfg)
    result = check_quality(dfs, cfg)

    for name, df in dfs.items():
        assert result["sizes"][name] == (df.shape[0], df.shape[1])
    assert sum(item["count"] for item in result["cross"]) > 0
