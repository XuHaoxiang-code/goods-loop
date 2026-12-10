# goods-loop 商品推荐实验

- 姓名：TODO
- 学号：TODO

## 环境

| 项 | 要求 |
| --- | --- |
| Python | 3.11（见 `.python-version`，要求 3.11–3.14） |
| 包管理 | [uv](https://docs.astral.sh/uv/) |
| 依赖 | 见 `pyproject.toml`（pandas / numpy / matplotlib / pyyaml / jinja2 / fastapi / uvicorn） |
| 配置 | 所有列名、路径、`TOP_N`、`NEIGHBOR_K` 均在 `config.yaml` |

```bash
uv sync --group dev     # 安装依赖
uv run ruff check src/  # 检查
```

## 数据来源

原始数据放在 `data/raw/`：

| 文件 | 说明 |
| --- | --- |
| `users.csv` | 用户表（ID、年龄、性别、职业） |
| `items.csv` | 商品表（ID、名称、类目、价格） |
| `ratings.csv` | 评分表（用户、商品、评分、时间戳） |

TODO：补充数据来源（课程提供 / 公开数据集名称与链接）、规模（用户数 / 商品数 / 评分数）、稀疏度。

## 算法流程

| 环节 | 模块 | 功能编号 | 产物 |
| --- | --- | --- | --- |
| 读数据 | `src/load.py` | 1 | 三张原始表 |
| 质检 | `src/quality.py` | 2 | `report/quality.md` |
| 清洗 | `src/clean.py` | 3 | `data/clean/*.csv` |
| 画像与标签 | `src/profile.py` | 4、5 | 用户画像、商品标签 |
| 评分矩阵 | `src/matrix.py` | 6 | `data/clean/rating_matrix.csv` |
| 相似度与近邻 | `src/similarity.py` | 7、8 | 用户相似度、Top-K 近邻 |
| 内容推荐 | `src/content.py` | 9 | 内容召回结果 |
| 协同过滤 | `src/usercf.py` | 10、11 | UserCF 结果、兜底结果 |
| 合并与理由 | `src/merge.py` | 12 | TOP_N 推荐 + 理由 |
| 图表 | `src/charts.py` | 13、14 | `report/figures/*.png` |
| 切分与指标 | `src/metrics.py` | 15、16 | `report/compare.md` |
| 建库与查询 | `src/db.py` | 18、19 | `report/rec.db` |
| Web 页面 | `src/web.py` | 20、21 | `/mine`、`/item` |
| 一键入口 | `src/main.py` | 22 | 全流程串联 |

## 结果

TODO：填写核心指标（Precision@K / Recall@K / HitRate）、算法对比结论与关键图表。

图表见 `report/figures/`，对比数据见 `report/compare.md`。

## 复现步骤

```bash
# 1. 安装依赖
uv sync --group dev

# 2. 按 config.yaml 准备的原始数据放入 data/raw/
#    users.csv  items.csv  ratings.csv

# 3. 一键跑完全流程（质检 → 清洗 → 推荐 → 评估 → 图表 → 入库）
uv run python src/main.py

# 4. 启动 Web 展示
uv run uvicorn web:app --app-dir src --reload --host 0.0.0.0 --port 8888
# 访问 http://127.0.0.1:8888/mine?user_id=<uid>
#      http://127.0.0.1:8888/item?item_id=<iid>

# 5. 查看报告
#    report/quality.md  compare.md  decision.md  defense.md  errors.md
```
