"""功能 18、19：SQLite 建库入库与查询。"""

from __future__ import annotations

import sqlite3

import pandas as pd


def init_db(cfg: dict) -> sqlite3.Connection:
    """功能 18：按 schema.sql 建库，并把清洗后的表与推荐结果写入 report/rec.db。"""
    raise NotImplementedError("功能 18：建库入库，待实现")


def query(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> pd.DataFrame:
    """功能 19：通用查询，返回 DataFrame。"""
    raise NotImplementedError("功能 19：数据库查询，待实现")
