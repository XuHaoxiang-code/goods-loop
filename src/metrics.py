"""功能 15、16、17：训练/测试划分、指标与双路对比结论。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from load import load_config


def split_train_test(
    ratings: pd.DataFrame, cfg: dict
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """功能 15：每个用户随机留出 1 条评分 ≥4 的记录作为测试集。

    测试集不参与相似度与推荐计算；输出 data/clean/train.csv、test.csv。
    必须在计算相似度之前调用，避免数据泄漏。
    """
    cols = cfg["columns"]["ratings"]
    user_col, score_col = cols["user"], cols["score"]
    seed = cfg.get("split", {}).get("seed", 42)

    score = pd.to_numeric(ratings[score_col], errors="coerce")
    high_mask = score >= cfg["recommend"]["high_score"]
    high = ratings[high_mask]
    # 每个有高分记录的用户随机留 1 条当答案；无高分记录的用户不进测试集
    test = high.groupby(user_col, group_keys=False).sample(n=1, random_state=seed)
    train = ratings.drop(test.index)

    out_train = Path(cfg["paths"]["train"])
    out_test = Path(cfg["paths"]["test"])
    out_train.parent.mkdir(parents=True, exist_ok=True)
    train.to_csv(out_train, index=False, encoding="utf-8")
    test.to_csv(out_test, index=False, encoding="utf-8")
    print(
        f"数据划分：训练集 {len(train)} 行，测试集 {len(test)} 行"
        f"（覆盖 {test[user_col].nunique()} 个有高分记录的用户）→ {out_train} / {out_test}"
    )
    return train, test


def evaluate(
    recommendations: pd.DataFrame,
    test: pd.DataFrame,
    cfg: dict,
    items: pd.DataFrame | None = None,
) -> dict[str, float]:
    """功能 16：计算 Precision@K、Recall@K、Coverage。

    - 推荐总条数由 TOP_N 决定（默认 30），评估时每用户只取前 eval_k 条（默认 10）
    - Precision@K = 推荐命中数 / K
    - Recall@K    = 推荐命中数 / 该用户测试集物品数，对用户取平均
    - Coverage     = 被推荐过的不同物品数 / 全库物品总数
    只评估同时出现在推荐结果与测试集中的用户。
    """
    user_col, item_col = "user_id", "item_id"
    if recommendations.empty or test.empty:
        return {"hits": 0, "precision": 0.0, "recall": 0.0, "coverage": 0.0, "evaluated_users": 0}

    k = int(cfg.get("recommend", {}).get("eval_k", 10))
    if "score" in recommendations.columns:
        recommendations = recommendations.sort_values("score", ascending=False)
    recommendations = recommendations.groupby(user_col, group_keys=False).head(k)

    rec_groups = recommendations.groupby(user_col)[item_col].apply(set)
    test_groups = test.groupby(user_col)[item_col].apply(set)
    users = sorted(set(rec_groups.index) & set(test_groups.index))

    hits_total = 0
    precisions, recalls = [], []
    for user in users:
        rec = rec_groups[user]
        truth = test_groups[user]
        hit = len(rec & truth)
        hits_total += hit
        precisions.append(hit / len(rec) if rec else 0.0)
        recalls.append(hit / len(truth) if truth else 0.0)

    precision = sum(precisions) / len(precisions) if precisions else 0.0
    recall = sum(recalls) / len(recalls) if recalls else 0.0

    if items is not None:
        total_items = items[cfg["columns"]["items"]["id"]].nunique()
    else:
        total_items = len(set(recommendations[item_col]) | set(test[item_col]))
    coverage = recommendations[item_col].nunique() / total_items if total_items else 0.0

    return {
        "hits": hits_total,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "coverage": round(coverage, 4),
        "evaluated_users": len(users),
    }


def write_metrics(rows: list[dict], cfg: dict) -> str:
    """把多路指标写成 report/metrics.csv，每行一个方法。"""
    df = pd.DataFrame(rows)
    out = Path(cfg["paths"]["metrics_csv"])
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, encoding="utf-8")
    print(f"指标写入：{out}")
    return str(out)


def write_compare(
    content_metrics: dict[str, float],
    cf_metrics: dict[str, float],
    cfg: dict,
) -> str:
    """功能 17：两路指标对比表 + 三行以上中文结论，写入 report/compare.md。"""
    content_metrics = {"method": "content", **content_metrics}
    cf_metrics = {"method": "usercf", **cf_metrics}
    write_metrics([content_metrics, cf_metrics], cfg)

    better = "内容推荐" if content_metrics["precision"] >= cf_metrics["precision"] else "协同过滤"
    recall_better = "内容推荐" if content_metrics["recall"] >= cf_metrics["recall"] else "协同过滤"
    coverage_better = "内容推荐" if content_metrics["coverage"] >= cf_metrics["coverage"] else "协同过滤"

    lines = [
        "# 双路推荐效果对比",
        "",
        "| 方法 | Precision@10 | Recall@10 | Coverage | 命中数 | 评估用户数 |",
        "|---|---:|---:|---:|---:|---:|",
        _row(content_metrics),
        _row(cf_metrics),
        "",
        "## 结论",
        "",
        f"1. 准确率（Precision@10）上 **{better}** 表现更好，说明它推的 Top-10 里更容易蒙对用户真正喜欢的物品。",
        f"2. 召回率（Recall@10）上 **{recall_better}** 更高；覆盖率（Coverage）上 **{coverage_better}** 推荐过的物品更多，对长尾商品更友好。",
        "3. 差距来源：内容推荐靠物品标签相似度，命中稳定但容易困在相似类目里；协同过滤靠邻居行为，能发掘跨类目兴趣，但受冷启动和邻居质量影响。",
        "4. 选型建议：冷启动用户先用热门兜底；有一定评分后，追求命中准度选内容推荐，希望覆盖更多品类、提升召回选协同过滤，最终合并两路取交集更稳。",
        "",
    ]
    out = Path(cfg["paths"]["compare_md"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"对比结论写入：{out}")
    return str(out)


def _row(m: dict) -> str:
    return (
        f"| {m['method']} | {m['precision']:.4f} | {m['recall']:.4f} | "
        f"{m['coverage']:.4f} | {m['hits']} | {m['evaluated_users']} |"
    )


if __name__ == "__main__":
    # 功能 15–17 自测入口：uv run python src/metrics.py
    # 注意：这里直接用全量数据生成的推荐结果做评估会有数据泄漏，
    #       正式评估必须先切分、再在 train 上训练，由 main.py 保证顺序。
    config = load_config()
    clean = pd.read_csv(config["paths"]["ratings_clean"])
    train, test = split_train_test(clean, config)

    items = pd.read_csv(config["paths"]["items_clean"])
    content = pd.read_csv(config["paths"]["content_topn"])
    cf = pd.read_csv(config["paths"]["cf_topn"])
    content_metrics = evaluate(content, test, config, items)
    cf_metrics = evaluate(cf, test, config, items)
    print("content:", content_metrics)
    print("usercf :", cf_metrics)
    write_compare(content_metrics, cf_metrics, config)
