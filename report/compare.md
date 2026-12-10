# 双路推荐对比

> 由 `src/metrics.py`（功能 16、17）生成：先切分、后训练，指标只统计测试集。

## 指标表

| 策略 | Precision@10 | Recall@10 | Coverage | 说明 |
| --- | --- | --- | --- | --- |
| 热门兜底 | TODO | TODO | TODO | 冷启动用户使用 |
| 内容推荐 | TODO | TODO | TODO | 基于物品标签 Jaccard |
| 协同过滤 | TODO | TODO | TODO | 基于用户余弦近邻 |
| 双路合并 | TODO | TODO | TODO | content / usercf / both |

## 中文结论（不少于三行）

1. TODO：哪一路更好，依据是哪个指标。
2. TODO：差距从哪来（标签覆盖 vs 相似用户数量、热门霸榜等）。
3. TODO：什么情况下该用哪一路，Coverage 偏低如何解释。
