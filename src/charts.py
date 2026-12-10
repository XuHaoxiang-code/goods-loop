"""功能 13、14：实验图表，输出到 report/figures/。"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # 不弹窗，直接落盘；服务器/无显示环境也能跑
import matplotlib.pyplot as plt
import pandas as pd

from load import load_config

# 中文标题不乱码的关键：指定中文字体，并让负号正常显示
plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "Arial Unicode MS",
    "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False


def _fig_dir(cfg: dict) -> Path:
    out = Path(cfg["paths"]["figures_dir"])
    out.mkdir(parents=True, exist_ok=True)
    return out


def plot_rating_distribution(ratings: pd.DataFrame, cfg: dict) -> str:
    """功能 13：1–5 分评分分布直方图，返回图片路径。"""
    score_col = cfg["columns"]["ratings"]["score"]
    counts = (
        pd.to_numeric(ratings[score_col], errors="coerce")
        .value_counts()
        .reindex([1, 2, 3, 4, 5], fill_value=0)
    )

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(counts.index.astype(str), counts.values, color="#4C72B0")
    ax.set_title("评分分布（1–5 分）")
    ax.set_xlabel("评分")
    ax.set_ylabel("条数")
    for x, v in enumerate(counts.values):
        ax.text(x, v, str(v), ha="center", va="bottom", fontsize=9)
    fig.tight_layout()

    path = _fig_dir(cfg) / "rating_distribution.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return str(path)


def plot_top_categories(items: pd.DataFrame, cfg: dict) -> str:
    """功能 13：Top10 类目物品数柱状图，返回图片路径。"""
    cat_col = cfg["columns"]["items"]["category"]
    top = items[cat_col].value_counts().head(10)

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(top.index[::-1], top.values[::-1], color="#55A868")
    ax.set_title("Top10 类目物品数")
    ax.set_xlabel("物品数")
    ax.set_ylabel("类目")
    for y, v in enumerate(top.values[::-1]):
        ax.text(v, y, f" {v}", va="center", fontsize=9)
    fig.tight_layout()

    path = _fig_dir(cfg) / "top_categories.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return str(path)


def plot_matrix_heatmap(matrix: pd.DataFrame, cfg: dict) -> str:
    """功能 14：评分矩阵 imshow 稀疏热力图，返回图片路径。"""
    arr = matrix.to_numpy(dtype=float)

    fig, ax = plt.subplots(figsize=(8, 6))
    im = ax.imshow(arr, aspect="auto", cmap="Blues", interpolation="nearest")
    ax.set_title(f"评分矩阵稀疏热力图（{matrix.shape[0]} 用户 × {matrix.shape[1]} 物品）")
    ax.set_xlabel("物品")
    ax.set_ylabel("用户")
    fig.colorbar(im, ax=ax, label="评分")
    fig.tight_layout()

    path = _fig_dir(cfg) / "matrix_heatmap.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return str(path)


def plot_route_compare(
    content_metrics: dict[str, float], cf_metrics: dict[str, float], cfg: dict
) -> str:
    """功能 14：两路命中数 / 覆盖率对比图，返回图片路径。

    指标字典期望包含 hits（命中数）与 coverage（覆盖率）两个键。
    """
    labels = ["内容推荐", "协同过滤"]
    hits = [float(content_metrics.get("hits", 0)), float(cf_metrics.get("hits", 0))]
    coverage = [
        float(content_metrics.get("coverage", 0)),
        float(cf_metrics.get("coverage", 0)),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].bar(labels, hits, color=["#4C72B0", "#DD8452"])
    axes[0].set_title("命中数对比")
    axes[0].set_ylabel("命中数")
    for i, v in enumerate(hits):
        axes[0].text(i, v, str(int(v)), ha="center", va="bottom", fontsize=9)

    axes[1].bar(labels, coverage, color=["#4C72B0", "#DD8452"])
    axes[1].set_title("覆盖率对比")
    axes[1].set_ylabel("覆盖率")
    axes[1].set_ylim(0, max(1.0, max(coverage) * 1.2))
    for i, v in enumerate(coverage):
        axes[1].text(i, v, f"{v:.1%}", ha="center", va="bottom", fontsize=9)

    fig.suptitle("双路推荐效果对比", fontsize=13)
    fig.tight_layout()

    path = _fig_dir(cfg) / "route_compare.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return str(path)


if __name__ == "__main__":
    # 功能 13、14 自测入口：uv run python src/charts.py
    # 双路对比图需要功能 16 的指标，待模块 6 完成后由 main.py 统一生成
    config = load_config()
    ratings = pd.read_csv(config["paths"]["ratings_clean"])
    items = pd.read_csv(config["paths"]["items_clean"])
    matrix = pd.read_csv(config["paths"]["rating_matrix"], index_col="user_id")

    print("评分分布图：", plot_rating_distribution(ratings, config))
    print("类目柱状图：", plot_top_categories(items, config))
    print("稀疏热力图：", plot_matrix_heatmap(matrix, config))
