"""功能 18、19：SQLite 建库、批量入库与查询验证。"""

from __future__ import annotations

import sqlite3

import pandas as pd


def init_db(cfg: dict) -> sqlite3.Connection:
    """功能 18：按 schema.sql 建 4 张表（users/items/ratings/recommendations）。

    用 executemany 参数化写入清洗后的表与推荐结果，
    写入行数需与 CSV 行数一致；数据库落在 report/rec.db。
    """
    raise NotImplementedError("功能 18：建库入库，待实现")


def run_queries(conn: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    """功能 19：三条验证查询。

    1. 某用户的 Top-10 推荐及理由
    2. 两路推荐重合的物品
    3. 某物品的评分人数与平均分
    """
    raise NotImplementedError("功能 19：SQL 查询验证，待实现")
