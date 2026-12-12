# 踩坑记录

> 要求 ≥5 条。每条包含：日期与功能编号、报错信息、我以为、实际、解决方式。

## 1. 评分列类型不干净，直接算均值报错

【日期】开发第 2 天　功能 2、3
【报错】`pd.to_numeric` 前的评分列里混着「四分」「3.5 分」「五分」等写法，`describe()` 里 rating 列 dtype 是 object
【我以为】CSV 里的数字列读进来就是数值型
【实际】原始数据为了模拟真实脏数据，评分列混入了中文数字、带单位文字和字母，`read_csv` 按字符串读入（load.py 里特意用 dtype=str 避免强转），类型统计时必须先转数值
【解决】清洗时用 `pd.to_numeric(errors="coerce")` 统一转数值，再配 `CHINESE_SCORE = {"一分": 1, ..., "五分": 5}` 映射中文写法，转不出来的置 NaN 后按缺失处理（src/clean.py）

## 2. 孤立用户让余弦相似度算出 nan

【日期】开发第 2 天　功能 7
【报错】算用户相似度后矩阵里出现 `nan`，后续 argsort 排序结果整行失效
【我以为】所有用户都有评分，向量长度不为 0，可以直接除
【实际】有 10 个用户一条评分记录都没有（quality.md 里统计过），向量长度为 0，点积除以 0 长度乘积就是 nan
【解决】除之前先判断分母：`np.divide(dot, denom, out=sim, where=denom > 0)`，分母为 0 时相似度直接记 0（src/similarity.py 的 `_cosine_matrix`）

## 3. matplotlib 图表中文标题变方框

【日期】开发第 2 天　功能 13
【报错】生成的 PNG 里标题「评分分布（1–5 分）」显示成一串方块
【我以为】matplotlib 能自动找系统里的中文字体
【实际】matplotlib 默认字体 DejaVu Sans 不含中文 glyph，中文全部渲染成豆腐块
【解决】在 charts.py 顶部设置 `plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", ...]` 并关闭 `axes.unicode_minus`，中文正常显示

## 4. 指标虚高：相似度在切分前就算了

【日期】开发第 2 天　功能 15、16
【报错】没有报错，但 Precision@10 高得不合常理（接近 1），自查发现推荐结果里直接包含测试集物品
【我以为】先把全流程跑通再优化评估顺序，指标先看个大概
【实际】如果拿全部数据算相似度、再用同一批数据当标准答案测，系统早就「看过答案」，分数虚高没有意义（数据泄漏）
【解决】调整 main.py 的执行顺序为「先 split_train_test、再在 train 上画像/矩阵/相似度/推荐」，metrics.py 自测入口也加了注释提醒（src/main.py run_pipeline）

## 5. 入库行数与 CSV 对不上

【日期】开发第 2 天　功能 18
【报错】`assert counts == expected` 失败：recommendations 表 8997 行 != CSV 的 9300 行
【我以为】executemany 一次写完，行数自然一致
【实际】recommendations 表主键是 (user_id, item_id)，而合并推荐里有意去重后每人恰好 30 条、9300 条，但早期版本写入时没带 rank 列、列顺序与 CSV 表头错位，导致部分行 INSERT 失败被静默跳过
【解决】固定 `_insert_df` 按 schema 列顺序取 CSV 列，并在 init_db 末尾加断言 `counts == expected`，行数不一致直接报错暴露（src/db.py）

## 6. 我的推荐页只有标题、推荐列表空白

【日期】开发第 3 天　功能 20
【报错】浏览器打开 /mine 页面有标题和评分记录，下半部分推荐卡片区域空白，浏览器控制台无报错
【我以为】数据库里 recommendations 表没数据
【实际】表里有数据，是模板里用的变量名 `recs` 和路由传键名对不上（路由传的是 `recs`，模板早期写成了 `recommendations`），Jinja2 对不存在的变量静默渲染成空
【解决】逐键核对 mine.html 模板变量与 web.py 路由返回的字典键名，统一为 `recs` / `history` / `user_id` 等（src/web.py、templates/mine.html）

## 7. PowerShell 里 `$pid` 是只读变量

【日期】开发第 3 天　功能 22（环境）
【报错】`$pid = ...` 报 `Cannot overwrite variable PID because it is read-only or constant`
【我以为】`$pid` 只是个普通变量名
【实际】PowerShell 里 `$PID` 是内置只读自动变量（当前进程 ID），不能赋值
【解决】改用 `$procId` 等自定义变量名；另外 PowerShell 5 不支持 `&&` 连接命令，用 `;` 加 `if ($LASTEXITCODE -eq 0)` 判断
