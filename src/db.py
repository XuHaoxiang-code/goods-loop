"""功能 18、19：SQLite 建库、批量入库与查询验证。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from load import load_config

# schema.sql 中各表的列顺序，与清洗后 CSV 表头保持一致
USERS_COLS = ["user_id", "name", "college", "dorm_building", "grade"]
ITEMS_COLS = ["item_id", "title", "category", "price_orig", "tags", "published_at"]
RATINGS_COLS = ["rating_id", "user_id", "item_id", "rating", "behavior", "created_at"]
RECO_COLS = ["user_id", "item_id", "score", "method", "reason"]  # rank 不落库


def _insert_df(conn: sqlite3.Connection, table: str, df: pd.DataFrame, columns: list[str]) -> int:
    """参数化 executemany 批量写入，避免字符串拼接带来的注入风险。"""
    placeholders = ",".join(["?"] * len(columns))
    sql = f"INSERT OR REPLACE INTO {table} ({','.join(columns)}) VALUES ({placeholders})"
    rows = [tuple(row) for row in df[columns].itertuples(index=False, name=None)]
    conn.executemany(sql, rows)
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def init_db(cfg: dict, dfs: dict[str, pd.DataFrame] | None = None) -> sqlite3.Connection:
    """功能 18：按 schema.sql 建 4 张表，参数化写入清洗数据与推荐结果。

    数据库落在 report/rec.db；每次调用都会按 schema 重建表，可重复执行。
    """
    db_path = Path(cfg["paths"]["db_path"])
    schema_path = Path(cfg["paths"]["schema"])
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(schema_path.read_text(encoding="utf-8"))

    if dfs is None:
        dfs = {
            "users": pd.read_csv(cfg["paths"]["users_clean"]),
            "items": pd.read_csv(cfg["paths"]["items_clean"]),
            "ratings": pd.read_csv(cfg["paths"]["ratings_clean"]),
            "recommendations": pd.read_csv(cfg["paths"]["recommendations"]),
        }

    counts = {
        "users": _insert_df(conn, "users", dfs["users"], USERS_COLS),
        "items": _insert_df(conn, "items", dfs["items"], ITEMS_COLS),
        "ratings": _insert_df(conn, "ratings", dfs["ratings"], RATINGS_COLS),
        "recommendations": _insert_df(conn, "recommendations", dfs["recommendations"], RECO_COLS),
    }
    conn.commit()

    expected = {name: len(dfs[name]) for name in ("users", "items", "ratings", "recommendations")}
    print("入库完成：", counts)
    assert counts == expected, f"入库行数与源数据不一致：{counts} != {expected}"
    return conn


def run_queries(
    conn: sqlite3.Connection,
    user_id: str | None = None,
    item_id: str | None = None,
) -> dict[str, pd.DataFrame]:
    """功能 19：三条验证查询，全部用 ? 占位参数化。

    1. 某用户的 Top-10 推荐及理由
    2. 同时被内容推荐与协同过滤推荐过的物品（两路重合）
    3. 某物品的评分人数与平均分
    """
    if user_id is None:
        row = conn.execute("SELECT user_id FROM recommendations LIMIT 1").fetchone()
        user_id = row[0] if row else None
    if item_id is None:
        row = conn.execute(
            "SELECT item_id FROM ratings GROUP BY item_id ORDER BY COUNT(*) DESC LIMIT 1"
        ).fetchone()
        item_id = row[0] if row else None

    top10 = pd.read_sql_query(
        "SELECT item_id, score, method, reason FROM recommendations "
        "WHERE user_id = ? ORDER BY score DESC LIMIT 10",
        conn,
        params=(user_id,) if user_id is not None else None,
    )

    overlap = pd.read_sql_query(
        "SELECT item_id, COUNT(DISTINCT method) AS route_count "
        "FROM recommendations WHERE method IN ('content', 'usercf') "
        "GROUP BY item_id HAVING COUNT(DISTINCT method) >= 2 "
        "ORDER BY route_count DESC, item_id LIMIT 50",
        conn,
    )

    item_stats = pd.read_sql_query(
        "SELECT COUNT(*) AS rating_count, ROUND(AVG(rating), 4) AS avg_rating "
        "FROM ratings WHERE item_id = ?",
        conn,
        params=(item_id,) if item_id is not None else None,
    )

    return {"user_top10": top10, "overlap_items": overlap, "item_stats": item_stats}


if __name__ == "__main__":
    # 功能 18、19 自测入口：uv run python src/db.py
    config = load_config()
    connection = init_db(config)
    results = run_queries(connection)
    print("用户 Top-10 推荐：")
    print(results["user_top10"].to_string(index=False))
    print("\n两路重合的物品（前 10）：")
    print(results["overlap_items"].head(10).to_string(index=False))
    print("\n物品评分统计：")
    print(results["item_stats"].to_string(index=False))
    connection.close()
