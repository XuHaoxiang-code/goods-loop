"""功能 2：数据质量检查。

逐表逐列排查缺失、重复、越界、类型、写法不统一、引用不存在等问题，
统计条数后写入 report/quality.md（中文，逐项写数字）。
"""

from __future__ import annotations

import pandas as pd


def check_quality(dfs: dict[str, pd.DataFrame], cfg: dict) -> dict:
    """返回结构化质检结果，供渲染 quality.md 与后续清洗对照。

    需覆盖：
    - users：主键重复、各列缺失、grade/college 写法不统一
    - items：title/category 缺失、tags 分隔符异常、price_orig 非数值或负数、
      published_at 格式不统一、category 同义异写
    - ratings：rating 非数值 / 越界 / 缺失、(user_id, item_id) 重复、
      behavior 非法值、孤儿 user_id / item_id、created_at 格式异常
    - 跨表：无任何评分的孤立用户数、无人评分的物品数
    """
    raise NotImplementedError("功能 2：数据质检，待实现")


def write_quality_report(result: dict, cfg: dict) -> None:
    """把质检结果写成 report/quality.md。"""
    raise NotImplementedError("功能 2：生成 quality.md，待实现")
