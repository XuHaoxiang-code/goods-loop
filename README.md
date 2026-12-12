# 校园好物循环智能推荐系统（goods-loop）

一个面向校园二手物品流转场景的推荐实验项目：从带脏数据的原始 CSV 出发，完成**数据质检 → 清洗 → 折扣定价 → 训练/测试切分 → 用户/物品画像 → 评分矩阵 → 相似度计算 → 内容推荐 + 协同过滤 + 冷启动兜底 → 双路合并 → 指标评估 → 可视化 → 入库 → Web 展示**的全链路；Web 端提供**注册 / 登录门禁、我的推荐、物品搜索、折扣现价、购物车与下单（演示支付方式）**，只有登录用户才能访问推荐与交易相关页面。

> 课程作业个人信息（请替换为本人实际信息）：
> - 姓名：TODO
> - 学号：TODO
> - 班级：26 级数据科学与大数据技术 TODO 班

## 环境与依赖

| 项 | 要求 |
| --- | --- |
| Python | 3.12（见 `.python-version`，`pyproject.toml` 要求 `>=3.12`） |
| 包管理 | [uv](https://docs.astral.sh/uv/)，不使用 pip |
| 运行依赖 | `pandas` / `numpy` / `matplotlib` / `pyyaml` / `jinja2` / `fastapi` / `uvicorn` / `python-multipart` / `itsdangerous`（见 `pyproject.toml`） |
| 开发依赖 | `pytest` / `ruff` / `httpx`（`--group dev`） |
| 配置 | 列名、路径、`TOP_N`、`NEIGHBOR_K`、折扣定价参数、Web 端口、会话密钥、注册校验规则全部在 `config.yaml`，代码中不硬编码 |

```bash
uv sync --group dev       # 装齐依赖（含开发依赖）
uv run ruff check src/    # 代码检查
uv run ruff format src/   # 代码格式化
```

> 生产环境请通过环境变量 `GOODS_LOOP_SESSION_SECRET` 覆盖 `config.yaml` 中的开发用会话密钥。

## 数据来源

`data/raw/` 下三份 UTF-8 CSV（第一行为列名），为合成模拟数据，不含真实个人信息：

| 文件 | 列 |
| --- | --- |
| `users.csv` | `user_id, name, college, dorm_building, grade` |
| `items.csv` | `item_id, title, category, price_orig, tags, published_at, bought_at, used_months` |
| `ratings.csv` | `rating_id, user_id, item_id, rating, behavior, created_at` |

当前规模（实际统计，见 `report/quality.md`）：

| 表 | 原始行数 | 清洗后行数 |
| --- | ---: | ---: |
| users | 312 | 310 |
| items | 522 | 520 |
| ratings | 9014 | 8997 |

说明：
- 原始数据已刻意注入缺失、重复、越界、写法不一致、孤儿引用等脏数据，用于验证质检与清洗模块。
- `items.csv` 使用**真实校园二手物品名称**（教材、数码、服饰、运动、生活、美妆、文具、电器 8 个品类），价格按品类合理定价并在典型二手价附近浮动；`title + tags` 共同充当物品描述，`item_id` 仅作内部主键与路由参数，页面不向用户展示。
- `bought_at`（购买时间）与 `used_months`（已使用月数）由 `item_id` 确定性生成，`bought_at` 恒早于 `published_at`，用于折扣定价。
- 重新生成模拟数据：`uv run python scratch/gen_raw_data.py`；换成真实数据后直接重跑 `src/main.py` 即可。

## 功能与算法流程

先切分、后训练，避免数据泄漏。`src/main.py` 一条命令跑完下列流程：

| 顺序 | 功能 | 模块 | 主要产物 |
| --- | --- | --- | --- |
| 1 | 原始数据导入 | `src/load.py` | 三张表 + 概览打印 |
| 2 | 数据质量检查 | `src/quality.py` | `report/quality.md` |
| 3 | 清洗与落盘 | `src/clean.py` | `data/clean/*_clean.csv` |
| 3.5 | 折扣定价（成色 / 使用时长 / 购买时间） | `src/pricing.py` | `data/clean/item_price.csv` |
| 4 | 训练/测试划分 | `src/metrics.py` | `data/clean/train.csv`、`test.csv` |
| 5 | 用户画像、物品标签拆分与画像 | `src/profile.py` | `user_profile.csv`、`item_tags.csv`、`item_profile.csv` |
| 6 | 评分矩阵与填充率 | `src/matrix.py` | `data/clean/rating_matrix.csv` |
| 7 | 用户余弦相似度 + K 近邻 | `src/similarity.py` | `data/clean/user_sim.csv` |
| 8 | 物品 Jaccard 相似度 | `src/similarity.py` | `data/clean/item_sim.csv` |
| 9 | 内容推荐（基于高分物品的标签相似） | `src/content.py` | `data/clean/content_topn.csv` |
| 10 | 协同过滤推荐（基于用户近邻） | `src/usercf.py` | `data/clean/cf_topn.csv` |
| 11 | 冷启动兜底（热门物品） | `src/usercf.py` | 并入推荐结果 |
| 12 | 双路合并与推荐理由 | `src/merge.py` | `data/clean/recommendations.csv` |
| 13 | 指标评估与双路对比结论 | `src/metrics.py` | `report/metrics.csv`、`report/compare.md` |
| 14 | 统计图表 | `src/charts.py` | `report/figures/*.png` |
| 15 | 建库入库 | `src/db.py` + `schema.sql` | `report/rec.db` |
| 16 | Web 展示（需登录） | `src/web.py` + `templates/` | `/login`、`/register`、`/mine`、`/item` |
| — | 物品搜索（名称 / 标签 / 分类） | `src/web.py` + `templates/search.html` | `/search` |
| — | 购物车与下单（演示支付方式） | `src/web.py` + `schema.sql` | `cart_items`、`orders`、`order_items` 表 |
| — | 用户注册 / 登录 / 会话 | `src/auth.py` | `accounts` 表（`schema.sql`） |
| — | 一键入口 | `src/main.py` | 一条命令从 CSV 到网页 |

## 用户模块（注册 / 登录门禁）

- `src/auth.py` 提供密码哈希、账号读写、输入校验与会话读写；密码用 **PBKDF2-HMAC-SHA256 + 每账号独立盐**哈希存储，绝不存明文。
- 账号表 `accounts` 与推荐数据集的 `users` 表**相互独立**：账号只是「登录门禁」，登录后仍从页面下拉框选择 `U0001~Uxxxx` 查看对应数据集用户的推荐。
- `src/web.py` 接入 `SessionMiddleware`（签名 cookie），`/mine`、`/item`、`/search`、`/cart`、`/orders` 均需登录，未登录访问会 303 跳转到 `/login`；注册成功后自动登录。
- 路由：`GET /`（→ `/mine`）、`GET/POST /login`、`GET/POST /register`、`GET /logout`；受保护页面 `GET /mine`、`GET /item`、`GET /search`、`GET /cart`、`GET /orders`、`GET /orders/{order_id}`，接口见下文搜索与购物车小节。
- 我的推荐页：Top-30 商品卡片网格，支持按**分类筛选**、按**推荐得分 / 现价**排序，并展示推荐来源（内容推荐 / 协同过滤 / 双路命中 / 热门兜底）与推荐理由。
- 推荐多样性：合并推荐时单个品类占比不超过 40%（`recommend.max_category_share`），避免 30 条推荐同类扎堆。

## 物品搜索

- `/search` 的关键词同时匹配**物品名称、标签、分类**，并可按分类下拉精确筛选；结果卡片展示现价、划线原价、折扣标签、标签与评分统计。
- 推荐页、详情页顶部均内置搜索入口；搜索结果卡片可直接「加入购物车」。

## 购物车与下单（演示）

- 物品详情页与搜索结果卡片均可「加入购物车」，购物车按登录账号隔离，重复加入同一物品只保留一条。
- `/cart` 列出购物车物品与合计金额，可选择**微信支付 / 支付宝 / 银行卡 / 校园一卡通 / 货到付款**后「提交订单」。
- 数量：购物车与订单明细均记录数量；因二手物品通常只有一件，数量固定为 **1（封顶 1 件）**，`POST /cart/quantity` 会把数量夹在 1~1 之间，合计金额 = 现价 × 数量。
- 下单**不接入真实支付**：只把支付方式与物品快照写入 `orders` / `order_items`，订单状态为「待支付」，页面明确提示不会产生扣款。
- 下单成功后清空购物车，跳转到 `/orders/{id}` 查看订单详情；`/orders` 查看当前账号的全部订单。
- 路由：`POST /cart/add`、`POST /cart/remove`、`GET /cart`、`POST /order/create`、`GET /orders`、`GET /orders/{order_id}`。

## 折扣定价（现价展示）

页面**主要显示折后现价**，原价以划线形式保留，并给出折扣标签（如「7.7 折」）。

- 折扣率 = **成色系数 × 使用时长系数 × 购买时间系数**，再夹在 `pricing.min_discount` ~ `pricing.max_discount` 之间；现价 = 原价 × 折扣率（保底 `pricing.min_price` 元）。
- 成色：从 `title + tags` 识别「未拆封 / 几乎全新 / 九成新 / 八成新 / 七成新」，未命中记「未知」，系数见 `config.yaml` 的 `pricing.condition_factors`。
- 使用时长：按 `used_months` 分档（0/3/6/12/24 个月以上）递减系数。
- 购买时间：按 `bought_at` 到 `pricing.reference_date` 的月数分档递减系数。
- 产物 `data/clean/item_price.csv`：物品、原价、成色、已使用月数、购买时间、三项系数、折扣率、现价。
- 实测：520 件物品平均折扣 **77.32%**（约 7.7 折），现价区间 0.50 ~ 3745.27 元。
- Web 展示：搜索卡片与物品详情显示现价 / 划线原价 / 折扣；**购物车合计与下单金额均按现价结算**，订单明细记录成交价。

## 评估结果

在测试集（300 个有高分记录的用户）上的双路对比（见 `report/compare.md`、`report/metrics.csv`）：

| 方法 | Precision@10 | Recall@10 | Coverage | 命中数 | 评估用户数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 内容推荐 content | 0.0023 | 0.0233 | 0.6962 | 7 | 300 |
| 协同过滤 usercf | 0.0020 | 0.0200 | 0.9019 | 6 | 300 |

结论：准确率与召回率上内容推荐略优；覆盖率上协同过滤更高，对长尾物品更友好。最终两路合并并对冷启动用户走热门兜底。

- 评分矩阵：300 用户 × 500 物品，填充率 5.80%（稀疏度 94.20%）。
- 合并推荐：310 个用户，共 9300 条（每人 30 条，`data/clean/recommendations.csv`）。
- 图表：`report/figures/`（评分分布、品类 Top、矩阵热力图、双路对比）。
- 数据库：`report/rec.db`（`users` / `items` / `ratings` / `recommendations` / `accounts` / `cart_items` / `orders` / `order_items`）。

## 项目结构

```
goods-loop/
├── config.yaml            # 全部配置：路径 / 列名 / 推荐参数 / 折扣定价 / Web / 会话 / 注册校验
├── schema.sql             # 数据库建表脚本（推荐数据 + accounts + 购物车 / 订单表）
├── src/                   # 实验代码（平铺模块，不作为可安装包）
│   ├── main.py            # 一键入口（含 --no-server 选项）
│   ├── load.py quality.py clean.py metrics.py
│   ├── profile.py matrix.py similarity.py
│   ├── content.py usercf.py merge.py
│   ├── pricing.py         # 折扣定价：成色 / 使用时长 / 购买时间 → 折扣率与现价
│   ├── charts.py db.py
│   ├── web.py             # FastAPI 应用 + 路由 + 登录门禁
│   └── auth.py            # 注册 / 登录 / 密码哈希 / 会话
├── templates/             # Jinja2 模板（mine / item / search / cart / orders / order_detail / login / register）
├── static/                # style.css
├── data/
│   ├── raw/               # 原始 CSV（模拟数据，可由 scratch/gen_raw_data.py 重生成）
│   └── clean/             # 清洗后与各阶段产物（.gitignore，运行时生成）
├── report/                # 质检报告 / 指标 / 对比 / 图表 / rec.db（部分运行时生成）
├── scratch/               # 一次性脚本（gen_raw_data.py，不进主线）
└── tests/                 # pytest 测试（114 条，覆盖各模块、Web 页面、购物车下单与折扣定价）
```

## 复现步骤

```bash
# 1. 安装依赖
uv sync --group dev

# 2. 确认 data/raw/ 下已有 users.csv、items.csv、ratings.csv
#    （仓库已自带模拟数据；如需重生成：uv run python scratch/gen_raw_data.py）

# 3. 一键跑通：质检 → 清洗 → 折扣定价 → 切分 → 画像 → 矩阵 → 相似度
#    → 双路推荐 + 兜底 → 合并 → 指标 → 图表 → 入库 → 起 Web 服务
uv run python src/main.py
#    只跑离线流程不启动服务（用于测试 / CI）：
#    uv run python src/main.py --no-server

# 4. 浏览器访问（需先注册 / 登录）
#    http://127.0.0.1:8000/             → 自动跳转 /mine
#    http://127.0.0.1:8000/login         登录
#    http://127.0.0.1:8000/register      注册（成功后自动登录）
#    http://127.0.0.1:8000/mine          我的推荐页（登录后可切换数据集用户）
#    http://127.0.0.1:8000/item          物品详情页
#    http://127.0.0.1:8000/search?q=教材  物品搜索（按名称 / 标签 / 分类，可按分类筛选）
#    http://127.0.0.1:8000/cart          购物车（选支付方式后提交订单，不接入真实支付）
#    http://127.0.0.1:8000/orders        我的订单

# 5. 查看报告
#    report/quality.md  metrics.csv  compare.md  decision.md  defense.md  errors.md
```

> 验收自检：删除 `data/clean/` 与 `report/rec.db` 后，重新执行第 3 步，必须仍能一键跑到网页。

## 测试

```bash
uv run pytest            # 运行全部 114 条测试
uv run pytest tests/ -q  # 简洁输出
```

测试覆盖：数据加载、质检、清洗、折扣定价、切分、画像、矩阵、相似度、内容推荐、协同过滤、合并、指标、图表、入库、用户模块，以及搜索、物品详情、购物车、下单、订单等页面的渲染、现价结算与登录门禁。
