"""功能 18、19 的测试：SQLite 建库入库与查询验证。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from db import init_db, run_queries

COLUMNS = {
    "users": {"id": "user_id"},
    "items": {"id": "item_id"},
    "ratings": {"user": "user_id", "item": "item_id", "score": "rating"},
}


def make_cfg(tmp_path: Path) -> dict:
    return {
        "paths": {
            "db_path": str(tmp_path / "rec.db"),
            "schema": str(ROOT / "schema.sql"),
            "users_clean": str(ROOT / "data" / "clean" / "users_clean.csv"),
            "items_clean": str(ROOT / "data" / "clean" / "items_clean.csv"),
            "ratings_clean": str(ROOT / "data" / "clean" / "ratings_clean.csv"),
            "recommendations": str(ROOT / "data" / "clean" / "recommendations.csv"),
        },
        "columns": COLUMNS,
    }


def make_dfs() -> dict[str, pd.DataFrame]:
    users = pd.DataFrame(
        {
            "user_id": ["U1", "U2"],
            "name": ["甲", "乙"],
            "college": ["信息院", "商学院"],
            "dorm_building": ["1栋", "2栋"],
            "grade": ["大一", "大二"],
        }
    )
    items = pd.DataFrame(
        {
            "item_id": ["I1", "I2", "I3"],
            "title": ["书1", "电脑", "衣架"],
            "category": ["图书", "数码", "生活"],
            "price_orig": [20.0, 3000.0, 15.0],
            "tags": ["考研;二手", "数码", "生活"],
            "published_at": ["2026-09-01", "2026-09-02", "2026-09-03"],
        }
    )
    ratings = pd.DataFrame(
        {
            "rating_id": [1, 2, 3, 4],
            "user_id": ["U1", "U1", "U2", "U2"],
            "item_id": ["I1", "I2", "I1", "I3"],
            "rating": [5, 3, 4, 5],
            "behavior": ["成交", "浏览", "收藏", "成交"],
            "created_at": ["2026-09-10", "2026-09-11", "2026-09-12", "2026-09-13"],
        }
    )
    recommendations = pd.DataFrame(
        {
            "user_id": ["U1", "U1", "U2"],
            "item_id": ["I1", "I2", "I1"],
            "score": [1.0, 0.9, 0.8],
            "method": ["content", "usercf", "usercf"],
            "reason": [
                "x'); DROP TABLE users; --",  # 恶意字符串，必须被当作普通文本
                "你给书1打了5分，这件与它标签相似",
                "2位与你口味相近的同学给了它高分",
            ],
            "rank": [1, 2, 1],
        }
    )
    return {"users": users, "items": items, "ratings": ratings, "recommendations": recommendations}


def test_init_db_row_counts_match(tmp_path):
    cfg = make_cfg(tmp_path)
    dfs = make_dfs()
    conn = init_db(cfg, dfs)

    for table, n in [("users", 2), ("items", 3), ("ratings", 4), ("recommendations", 3)]:
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == n
    conn.close()
    assert Path(cfg["paths"]["db_path"]).exists()


def test_init_db_is_idempotent(tmp_path):
    cfg = make_cfg(tmp_path)
    dfs = make_dfs()
    init_db(cfg, dfs)
    conn = init_db(cfg, dfs)  # 重复执行不应报错、也不应重复堆积
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2
    conn.close()


def test_parameterized_prevents_injection(tmp_path):
    cfg = make_cfg(tmp_path)
    conn = init_db(cfg, make_dfs())

    # 恶意 reason 被原样存进库，但 users 表安然无恙
    reason = conn.execute(
        "SELECT reason FROM recommendations WHERE user_id='U1' AND item_id='I1'"
    ).fetchone()[0]
    assert reason == "x'); DROP TABLE users; --"
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2
    conn.close()


def test_run_queries_three_results(tmp_path):
    cfg = make_cfg(tmp_path)
    conn = init_db(cfg, make_dfs())
    result = run_queries(conn, user_id="U1", item_id="I1")

    top10 = result["user_top10"]
    assert list(top10["item_id"]) == ["I1", "I2"]  # 按 score 降序
    assert set(top10.columns) == {"item_id", "score", "method", "reason"}

    assert "I1" in set(result["overlap_items"]["item_id"])  # 同时被 content 与 usercf 推荐

    stats = result["item_stats"].iloc[0]
    assert stats["rating_count"] == 2
    assert stats["avg_rating"] == pytest.approx(4.5)
    conn.close()


USERS_CLEAN = ROOT / "data" / "clean" / "users_clean.csv"


@pytest.mark.skipif(not USERS_CLEAN.exists(), reason="缺少 data/clean 下的清洗数据")
def test_db_on_real_data(tmp_path):
    cfg = make_cfg(tmp_path)
    conn = init_db(cfg)  # 走 CSV 读取分支

    expected = {
        "users": len(pd.read_csv(cfg["paths"]["users_clean"])),
        "items": len(pd.read_csv(cfg["paths"]["items_clean"])),
        "ratings": len(pd.read_csv(cfg["paths"]["ratings_clean"])),
        "recommendations": len(pd.read_csv(cfg["paths"]["recommendations"])),
    }
    for table, n in expected.items():
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == n

    result = run_queries(conn)
    assert not result["user_top10"].empty
    assert result["item_stats"].iloc[0]["rating_count"] > 0
    conn.close()
