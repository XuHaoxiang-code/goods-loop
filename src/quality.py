"""功能 2：数据质量检查。

逐表逐列排查缺失、重复、越界、类型、写法不统一、引用不存在等问题，
统计条数后写入 report/quality.md（中文，逐项写数字）。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from load import load_config, load_raw, parse_datetime

# 标准取值（与 config.yaml 中的列名对应）
STANDARD_GRADES = {"大一", "大二", "大三", "大四"}
STANDARD_CATEGORIES = {"图书", "数码", "服饰", "运动", "生活", "美妆", "文具", "电器"}


def _find(column: str, issue: str, count: int) -> dict:
    """构造一条质检结论。"""
    return {"column": column, "issue": issue, "count": int(count)}


def check_quality(dfs: dict[str, pd.DataFrame], cfg: dict) -> dict:
    """返回结构化质检结果，供渲染 quality.md 与后续清洗对照。"""
    cols = cfg["columns"]
    users, items, ratings = dfs["users"], dfs["items"], dfs["ratings"]
    u_id, u_grade = cols["users"]["id"], cols["users"]["grade"]
    i_id, i_cat = cols["items"]["id"], cols["items"]["category"]
    i_price, i_tags = cols["items"]["price_orig"], cols["items"]["tags"]
    i_pub = cols["items"]["published_at"]
    r_id, r_user, r_item = cols["ratings"]["id"], cols["ratings"]["user"], cols["ratings"]["item"]
    r_score, r_behavior = cols["ratings"]["score"], cols["ratings"]["behavior"]
    r_time = cols["ratings"]["created_at"]
    behaviors = set(cfg["behaviors"])
    score_min, score_max = cfg["recommend"]["min_score"], cfg["recommend"]["max_score"]

    result: dict = {
        "sizes": {
            "users": (len(users), users.shape[1]),
            "items": (len(items), items.shape[1]),
            "ratings": (len(ratings), ratings.shape[1]),
        },
        "users": [],
        "items": [],
        "ratings": [],
        "cross": [],
    }

    # ---------- users ----------
    result["users"].append(_find(u_id, "主键重复（重复行数）", users[u_id].duplicated().sum()))
    result["users"].append(_find("整行", "完全重复的记录", users.duplicated().sum()))
    for col in users.columns:
        missing = users[col].isna().sum()
        if missing:
            result["users"].append(_find(col, "缺失值", missing))
    grade_norm = users[u_grade].astype(str).str.strip()
    abnormal_grade = users[grade_norm.notna() & ~grade_norm.isin(STANDARD_GRADES)].shape[0]
    result["users"].append(_find(u_grade, "写法不统一（非大一/大二/大三/大四）", abnormal_grade))

    # ---------- items ----------
    result["items"].append(_find(i_id, "主键重复（重复行数）", items[i_id].duplicated().sum()))
    result["items"].append(_find("整行", "完全重复的记录", items.duplicated().sum()))
    for col in items.columns:
        missing = items[col].isna().sum()
        if missing:
            result["items"].append(_find(col, "缺失值", missing))
    price_text = items[i_price].astype(str).str.strip()
    price_num = pd.to_numeric(price_text, errors="coerce")
    result["items"].append(_find(i_price, "非数值（含单位、文字、字母）", price_num.isna().sum() - items[i_price].isna().sum()))
    result["items"].append(_find(i_price, "负数", (price_num < 0).sum()))
    cat_norm = items[i_cat].astype(str).str.strip()
    result["items"].append(_find(i_cat, "同义异写或非标准分类", items[i_cat].notna().sum() - cat_norm.isin(STANDARD_CATEGORIES).sum()))
    tag_text = items[i_tags].astype(str)
    tag_bad = tag_text.str.contains(r"^\s*$|^[；;]|[；;]$|[；;]\s*[；;]", na=False).sum()
    result["items"].append(_find(i_tags, "空标签或首尾/连续分号", tag_bad))
    pub_parsed = parse_datetime(items[i_pub])
    result["items"].append(_find(i_pub, "无法解析的日期格式", pub_parsed.isna().sum() - items[i_pub].isna().sum()))

    # ---------- ratings ----------
    for col in ratings.columns:
        if col == r_score:
            continue
        missing = ratings[col].isna().sum()
        if missing:
            result["ratings"].append(_find(col, "缺失值", missing))
    result["ratings"].append(_find(r_score, "缺失值", ratings[r_score].isna().sum()))
    score_num = pd.to_numeric(ratings[r_score].astype(str).str.strip(), errors="coerce")
    result["ratings"].append(_find(r_score, "非数值评分", score_num.isna().sum() - ratings[r_score].isna().sum()))
    out_of_range = ((score_num < score_min) | (score_num > score_max)).fillna(False).sum()
    result["ratings"].append(_find(r_score, f"越界（不在 {score_min}-{score_max}）", out_of_range))
    result["ratings"].append(_find(r_id, "重复记录编号（重复行数）", ratings[r_id].duplicated().sum()))
    result["ratings"].append(_find(f"{r_user}+{r_item}", "同一用户对同一物品重复评分", ratings.duplicated(subset=[r_user, r_item]).sum()))
    behavior_norm = ratings[r_behavior].astype(str).str.strip()
    result["ratings"].append(_find(r_behavior, "非法行为类型", ratings[r_behavior].notna().sum() - behavior_norm.isin(behaviors).sum()))
    orphan_user = ratings[r_user].notna() & ~ratings[r_user].isin(users[u_id])
    orphan_item = ratings[r_item].notna() & ~ratings[r_item].isin(items[i_id])
    result["ratings"].append(_find(r_user, "孤儿记录（用户不存在）", orphan_user.sum()))
    result["ratings"].append(_find(r_item, "孤儿记录（物品不存在）", orphan_item.sum()))
    time_parsed = parse_datetime(ratings[r_time])
    result["ratings"].append(_find(r_time, "无法解析的日期格式", time_parsed.isna().sum() - ratings[r_time].isna().sum()))

    # ---------- 跨表 ----------
    silent_users = set(users[u_id].dropna()) - set(ratings[r_user].dropna())
    silent_items = set(items[i_id].dropna()) - set(ratings[r_item].dropna())
    result["cross"].append(_find(u_id, "一条评分都没有的孤立用户", len(silent_users)))
    result["cross"].append(_find(i_id, "无人评分的物品", len(silent_items)))
    return result


def _render_section(title: str, rows: list[dict]) -> list[str]:
    lines = [f"## {title}", "", "| 问题 | 涉及列 | 条数 |", "| --- | --- | --- |"]
    for row in rows:
        lines.append(f"| {row['issue']} | `{row['column']}` | {row['count']} |")
    lines.append("")
    return lines


def write_quality_report(result: dict, cfg: dict) -> None:
    """把质检结果写成 report/quality.md。"""
    sizes = result["sizes"]
    lines = [
        "# 数据质检报告",
        "",
        "> 由 `src/quality.py`（功能 2）根据 `data/raw/` 自动生成，条数均为实际统计值。",
        "",
        "## 1. 数据规模",
        "",
        "| 表 | 行数 | 列数 |",
        "| --- | --- | --- |",
    ]
    for name, (rows, cols_) in sizes.items():
        lines.append(f"| {name} | {rows} | {cols_} |")
    lines.append("")
    lines += _render_section("2. users 用户表", result["users"])
    lines += _render_section("3. items 物品表", result["items"])
    lines += _render_section("4. ratings 评分表", result["ratings"])
    lines += _render_section("5. 跨表检查", result["cross"])

    all_findings = result["users"] + result["items"] + result["ratings"] + result["cross"]
    total = sum(item["count"] for item in all_findings)
    kinds = sum(1 for item in all_findings if item["count"] > 0)
    lines += [
        "## 6. 结论",
        "",
        f"- 共检查出 {kinds} 类问题，累计 {total} 条（同一行可能命中多类问题）。",
        (
            "- 处理原则：主键重复与完全重复行去重；无法解析的评分与越界评分剔除；"
            "缺失字段按「未知/默认值」补齐；分类与年级等文本统一为标准写法；"
            "孤儿评分直接删除；日期统一为 `YYYY-MM-DD HH:MM:SS`。"
        ),
        "- 清洗前后行数对比见功能 3 的运行日志与 `data/clean/` 下的三份 CSV。",
        "",
    ]
    out = Path(cfg["paths"]["quality_md"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"已生成质检报告：{out}")


if __name__ == "__main__":
    # 功能 2 自测入口：uv run python src/quality.py
    config = load_config()
    write_quality_report(check_quality(load_raw(config), config), config)
