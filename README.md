# 校园好物循环智能推荐系统（goods-loop）

- 姓名：TODO
- 学号：TODO
- 班级：26 级数据科学与大数据技术 TODO 班

## 环境

| 项 | 要求 |
| --- | --- |
| Python | 3.12（见 `.python-version`） |
| 包管理 | [uv](https://docs.astral.sh/uv/)，不使用 pip |
| 依赖 | 见 `pyproject.toml`（pandas / numpy / matplotlib / pyyaml / jinja2 / fastapi / uvicorn） |
| 配置 | 列名、路径、`TOP_N`、`NEIGHBOR_K` 全部在 `config.yaml`，代码中不硬编码 |

```bash
uv sync --group dev     # 按 pyproject.toml 装齐依赖
uv run ruff check src/  # 代码检查
```

## 数据来源

`data/raw/` 下三份 UTF-8 CSV（第一行为列名），数据为课堂提供的合成数据，不含真实个人信息：

| 文件 | 列 |
| --- | --- |
| `users.csv` | `user_id, name, college, dorm_building, grade` |
| `items.csv` | `item_id, title, category, price_orig, tags, published_at` |
| `ratings.csv` | `rating_id, user_id, item_id, rating, behavior, created_at` |

规模与问题分布（缺失、重复、越界、写法不一致等）见 `report/quality.md`。

> 当前 `data/raw/` 下为模拟数据（`uv run python scratch/gen_raw_data.py` 可重新生成）：
> users 312 行、items 522 行、ratings 9014 行，已刻意注入缺失、重复、越界、格式不一致等脏数据。
> 换成课堂真实数据后，直接重跑 `src/main.py` 即可。

## 算法流程

先切分、后训练，避免数据泄漏。`src/main.py` 按下列顺序一条命令跑完：

| 顺序 | 功能 | 模块 | 产物 |
| --- | --- | --- | --- |
| 1 | 原始数据导入 | `src/load.py` | 三张表 + 概览打印 |
| 2 | 数据质量检查 | `src/quality.py` | `report/quality.md` |
| 3 | 清洗与落盘 | `src/clean.py` | `data/clean/*_clean.csv` |
| 4 | 训练/测试划分 | `src/metrics.py` | `data/clean/train.csv`、`test.csv` |
| 5 | 用户画像、物品标签 | `src/profile.py` | `user_profile.csv`、`item_tags.csv`、`item_profile.csv` |
| 6 | 评分矩阵与填充率 | `src/matrix.py` | `data/clean/rating_matrix.csv` |
| 7 | 用户余弦相似 + K 近邻、物品 Jaccard | `src/similarity.py` | `user_sim.csv`、`item_sim.csv` |
| 8 | 内容推荐 / 协同过滤 / 兜底 | `src/content.py`、`src/usercf.py` | `content_topn.csv`、`cf_topn.csv` |
| 9 | 双路合并与理由 | `src/merge.py` | `data/clean/recommendations.csv` |
| 10 | 指标与对比结论 | `src/metrics.py` | `report/metrics.csv`、`report/compare.md` |
| 11 | 统计图 | `src/charts.py` | `report/figures/*.png` |
| 12 | 建库入库与查询 | `src/db.py` | `report/rec.db` |
| 13 | Web 页面 | `src/web.py` | `/mine`、`/item` |
| — | 一键入口 | `src/main.py` | 一条命令从 CSV 到网页 |

## 结果

TODO：填写 Precision@10、Recall@10、Coverage 三个指标，以及两路对比结论。

- 指标表：`report/metrics.csv`
- 双路对比：`report/compare.md`
- 图表：`report/figures/`
- 数据库：`report/rec.db`（4 张表，`recommendations` 有数据）

## 复现步骤

```bash
# 1. 安装依赖
uv sync --group dev

# 2. 确认 data/raw/ 下已有 users.csv、items.csv、ratings.csv

# 3. 一键跑通（清洗 → 切分 → 画像 → 矩阵 → 相似度 → 双路推荐 → 合并 → 指标 → 图 → 入库 → 起服务）
uv run python src/main.py

# 4. 浏览器访问
#    http://127.0.0.1:8000/mine?user_id=<uid>   我的推荐页
#    http://127.0.0.1:8000/item?item_id=<iid>   物品详情页

# 5. 查看报告
#    report/quality.md  metrics.csv  compare.md  decision.md  defense.md  errors.md
```

> 验收自检：删除 `data/clean/` 与 `report/rec.db` 后，重新执行第 3 步，必须仍能一键跑到网页。
