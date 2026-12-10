# 模块 8（Web 界面）测试报告

- 测试日期：2026-12-10
- 测试范围：功能 20（/mine 我的推荐页）、功能 21（/item 物品详情页）、功能 22（一键启动从原始数据跑到网页）
- 执行人：自动化测试（pytest + FastAPI TestClient + HTTP 冒烟）

## 1. 测试环境

| 项 | 值 |
|---|---|
| 操作系统 | Windows |
| Python | 3.12（uv 管理，.python-version 指定） |
| 依赖安装 | `uv sync --group dev`（含 pytest、ruff、httpx） |
| 框架 | FastAPI + Jinja2 + Uvicorn + sqlite3 |
| 代码风格 | `uv run ruff check src/ tests/`（0 error） |

## 2. 测试用例与结果

### 2.1 单元 / 集成测试

执行命令：`uv run pytest tests/ -q`，全仓 **63 passed，0 failed**（含本模块新增 6 个用例与之前 57 个回归用例）。

| 测试文件 | 用例 | 验证点 | 结果 |
|---|---|---|---|
| tests/test_web.py | test_mine_page_renders_history_and_recs | /mine 渲染评分记录物品名、推荐物品名、method 标记、中文推荐理由 | 通过 |
| tests/test_web.py | test_mine_page_default_user_and_unknown_user | 缺省 user_id 不崩溃；未知用户返回 200 并提示「暂无推荐结果」 | 通过 |
| tests/test_web.py | test_item_page_renders_info_and_similar | /item 渲染标题、评分人数、相似物品与相似度 | 通过 |
| tests/test_web.py | test_item_page_unknown_item | 未知 item_id 返回 200 并提示「未找到该物品」 | 通过 |
| tests/test_web.py | test_static_css_served | /static/style.css 返回 200 | 通过 |
| tests/test_main.py | test_pipeline_runs_from_raw_and_web_works | 从 data/raw 一键跑通：18 个产物文件 + 4 张图全部生成；train/test 行数守恒；推荐非空；评估覆盖用户；/mine 与 /item 均 200 | 通过 |

> test_main.py 的端到端用例把所有产物路径重定向到临时目录，原始数据不变，专门验证「删掉 data/clean 和 rec.db 后一条命令仍能重建」这一验收点（功能 22 最后一条）。

### 2.2 真实数据一键跑通冒烟

执行：`uv run python src/main.py --no-server`，从原始数据一路跑到入库（不启服务），关键输出：

```
数据划分：训练集 8697 行，测试集 300 行（覆盖 300 个有高分记录的用户）
评分矩阵：300 用户 × 500 物品，填充率 5.80%（稀疏度 94.20%）
冷启动兜底：10 个新用户，共 100 条
推荐总榜：310 个用户，共 3100 条
内容推荐指标：hits=14, precision=0.0047, recall=0.0467, coverage=0.8173
协同过滤指标：hits=9,  precision=0.0030, recall=0.0300, coverage=0.9058
入库完成：users=310, items=520, ratings=8997, recommendations=3100
```

指标非零且协同过滤覆盖率更高（0.9058 > 0.8173），与「先切分、后训练」的无泄漏评估预期一致，说明功能 22 的执行顺序正确。

### 2.3 服务与页面渲染冒烟

启动 `uv run python src/web.py`（rec.db 已由主流程生成），对真实数据请求：

| 请求 | 状态码 | 响应大小 | 关键内容校验 |
|---|---|---|---|
| GET http://127.0.0.1:8000/mine | 200 | 34779 字节 | 含「为你推荐」区块 |
| GET http://127.0.0.1:8000/item | 200 | 1813 字节 | 含「相似物品」区块 |

两个页面均有真实数据，推荐链路完整，无报错。

## 3. 已知问题与说明

- **httpx 弃用警告**：运行 pytest 时 starlette 提示 `Using httpx with starlette.testclient is deprecated; install httpx2`。这是依赖库层面的版本提示，**不影响测试执行与断言**，全部用例仍通过。待 FastAPI/starlette 后续版本适配 httpx2 后再升级即可。
- `report/metrics.csv`、`report/rec.db` 为运行产物，已在 `.gitignore` 中忽略，不纳入版本管理；`report/compare.md` 保留本次真实指标快照作为交付物。

## 4. 结论

模块 8 三项功能全部实现并通过测试：功能 20、21 的两个页面用 Jinja2 渲染真实数据、缺省与异常参数友好不崩溃；功能 22 一条命令从 `data/raw` 原始数据跑完质检 → 清洗 → 切分 → 画像 → 矩阵 → 相似度 → 双路推荐 → 合并 → 指标 → 图表 → 入库 → 起服务，中间产物可从零重建。建议保留 `--no-server` 开关用于测试 / CI 场景。
