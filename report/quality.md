# 数据质检报告

> 由 `src/quality.py`（功能 2）生成，每项必须写具体条数。

## 1. 数据规模

| 表 | 行数 | 列数 |
| --- | --- | --- |
| users | TODO | 5 |
| items | TODO | 6 |
| ratings | TODO | 6 |

## 2. users

| 问题 | 列 | 条数 |
| --- | --- | --- |
| 主键重复 | `user_id` | TODO |
| 缺失值 | `name` / `college` / `dorm_building` / `grade` | TODO |
| 写法不统一 | `grade`、`college` | TODO |
| 整行重复 | — | TODO |

## 3. items

| 问题 | 列 | 条数 |
| --- | --- | --- |
| 主键重复 | `item_id` | TODO |
| 缺失值 | `title` / `category` | TODO |
| 非数值 / 负数 | `price_orig` | TODO |
| 分隔符异常（空 tags、连续分号等） | `tags` | TODO |
| 日期格式不统一 | `published_at` | TODO |
| 同义异写 | `category` | TODO |

## 4. ratings

| 问题 | 列 | 条数 |
| --- | --- | --- |
| 非数值评分 | `rating` | TODO |
| 评分越界（<1 或 >5） | `rating` | TODO |
| 缺失值 | `rating` / `behavior` / `created_at` | TODO |
| 重复评分 | (`user_id`, `item_id`) 组合 | TODO |
| 非法行为类型 | `behavior` | TODO |
| 孤儿记录（用户 / 物品不存在） | `user_id` / `item_id` | TODO |
| 日期格式异常 | `created_at` | TODO |

## 5. 跨表检查

| 问题 | 条数 |
| --- | --- |
| 一条评分都没有的孤立用户 | TODO |
| 无人评分的物品 | TODO |

## 6. 结论

TODO：哪些问题必须清洗、哪些可以保留，清洗规则如何确定。
