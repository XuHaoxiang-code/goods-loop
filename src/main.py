"""功能 22：一键入口，从原始数据一路跑到网页。

用法：
    uv run python src/main.py
    # 浏览器访问 http://127.0.0.1:8000

执行顺序（先切分、后训练，避免数据泄漏）：
    1 读数据 → 2 质检 → 3 清洗 → 15 切分
    → 4、5 画像 → 6 评分矩阵 → 7、8 相似度
    → 9 内容推荐 / 10 协同过滤 / 11 兜底 → 12 合并与理由
    → 16 指标 → 17 对比结论 → 13、14 图表 → 18、19 入库
    → 20、21 起服务
"""

from __future__ import annotations

import argparse
from profile import build_item_profile, build_user_profile, split_item_tags

import uvicorn

from charts import (
    plot_matrix_heatmap,
    plot_rating_distribution,
    plot_route_compare,
    plot_top_categories,
)
from clean import clean_and_save
from content import build_content_topn
from db import init_db
from load import load_config, load_raw
from matrix import build_matrix
from merge import merge_recommendations
from metrics import evaluate, split_train_test, write_compare
from pricing import build_prices, save_prices
from quality import check_quality, write_quality_report
from similarity import item_similarity, user_similarity
from usercf import build_cf_topn, build_fallback
from web import create_app


def run_pipeline(cfg: dict) -> tuple[dict, dict]:
    """完整离线流程：从原始数据生成所有中间产物并入库，返回两路指标。"""
    # 功能 1–3：读、质检、清洗
    raw = load_raw(cfg)
    quality_result = check_quality(raw, cfg)
    write_quality_report(quality_result, cfg)
    clean = clean_and_save(raw, cfg)

    # 折扣定价：按成色 / 使用时长 / 购买时间算出折扣率与现价
    save_prices(build_prices(clean["items"], cfg), cfg)

    # 功能 15：先切分，后续训练只用 train
    train, test = split_train_test(clean["ratings"], cfg)
    dfs_train = {"users": clean["users"], "items": clean["items"], "ratings": train}

    # 功能 4–6：画像与评分矩阵（基于 train）
    build_user_profile(dfs_train, cfg)
    item_tags = split_item_tags({"items": clean["items"]}, cfg)
    build_item_profile(dfs_train, cfg)
    matrix, fill_rate = build_matrix(train, cfg)
    print(f"评分矩阵填充率：{fill_rate:.2%}")

    # 功能 7、8：相似度
    user_sim = user_similarity(matrix, cfg)
    item_sim = item_similarity(item_tags, cfg)

    # 功能 9–12：双路推荐 + 兜底 + 合并
    content_rec = build_content_topn({**dfs_train, "item_sim": item_sim}, cfg)
    cf_rec = build_cf_topn(
        {"users": clean["users"], "rating_matrix": matrix, "user_sim": user_sim}, cfg
    )
    fallback_rec = build_fallback(dfs_train, cfg)
    recommendations = merge_recommendations(
        content_rec, cf_rec, fallback_rec, cfg, items=clean["items"]
    )
    print(f"合并推荐：{recommendations['user_id'].nunique()} 个用户，共 {len(recommendations)} 条")

    # 功能 16、17：在 test 上评估并写对比结论
    content_metrics = evaluate(content_rec, test, cfg, clean["items"])
    cf_metrics = evaluate(cf_rec, test, cfg, clean["items"])
    print("内容推荐指标：", content_metrics)
    print("协同过滤指标：", cf_metrics)
    write_compare(content_metrics, cf_metrics, cfg)

    # 功能 13、14：图表
    plot_rating_distribution(clean["ratings"], cfg)
    plot_top_categories(clean["items"], cfg)
    plot_matrix_heatmap(matrix, cfg)
    plot_route_compare(content_metrics, cf_metrics, cfg)

    # 功能 18、19：入库（清洗数据 + 推荐结果，查询留给 Web）
    conn = init_db(cfg)
    conn.close()
    print("离线流程完成，开始启动 Web 服务……")
    return content_metrics, cf_metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="校园好物循环智能推荐系统：一键启动")
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    parser.add_argument(
        "--no-server",
        action="store_true",
        help="只跑完离线流程并入库，不启动 Web 服务（用于测试 / CI）",
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    run_pipeline(cfg)

    if args.no_server:
        return

    app = create_app(cfg)
    print(f"服务已启动，浏览器访问 http://{cfg['web']['host']}:{cfg['web']['port']}")
    uvicorn.run(app, host=cfg["web"]["host"], port=cfg["web"]["port"], log_level="info")


if __name__ == "__main__":
    main()
