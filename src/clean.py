"""功能 3：清洗、标准化并落盘到 data/clean/。"""

from __future__ import annotations

import pandas as pd


def clean_and_save(dfs: dict[str, pd.DataFrame], cfg: dict) -> dict[str, pd.DataFrame]:
    """按功能 2 的发现逐类清洗，写回 data/clean/ 三份 CSV。

    处理类别：
    1. 类型标准化（rating/price_orig 转数值，*_id 统一为字符串）
    2. 去重（ratings 按 (user_id, item_id) 保留一条，规则需写死并说明）
    3. 异常值（评分越界、负价格）
    4. 文本规范化（strip、全半角、category/grade/behavior 统一写法）
    5. 引用完整性（删除 users/items 中不存在的 user_id / item_id）
    6. 日期统一格式（published_at、created_at）

    返回清洗后的三张表，并打印清洗前后行数对比。
    """
    raise NotImplementedError("功能 3：清洗落盘，待实现")
