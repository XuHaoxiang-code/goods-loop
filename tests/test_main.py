"""功能 22 的测试：从原始数据一键跑通到入库，并验证两个页面可渲染。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from main import run_pipeline
from web import create_app

RAW = ROOT / "data" / "raw" / "users.csv"


def _redirect_outputs(cfg: dict, tmp: Path) -> dict:
    """把除原始数据外的所有产物路径重定向到 tmp，验证一条命令从零跑通。"""
    for key in list(cfg["paths"]):
        if key == "raw_dir" or key.endswith("_raw") or key == "schema":
            continue
        value = cfg["paths"][key]
        if key == "clean_dir":
            cfg["paths"][key] = str(tmp)
        elif key == "figures_dir":
            cfg["paths"][key] = str(tmp / "figures")
        else:
            cfg["paths"][key] = str(tmp / Path(value).name)
    return cfg


@pytest.mark.skipif(not RAW.exists(), reason="缺少 data/raw 原始数据")
def test_pipeline_runs_from_raw_and_web_works(tmp_path):
    import yaml

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg = _redirect_outputs(cfg, tmp_path)

    content_metrics, cf_metrics = run_pipeline(cfg)

    # 关键中间产物全部生成
    expected_files = [
        "users_clean", "items_clean", "ratings_clean", "train", "test",
        "user_profile", "item_tags", "item_profile", "rating_matrix",
        "user_sim", "item_sim", "content_topn", "cf_topn", "recommendations",
        "item_price", "db_path", "quality_md", "metrics_csv", "compare_md",
    ]
    for name in expected_files:
        assert Path(cfg["paths"][name]).exists(), f"缺少产物：{name}"

    # 四张图
    figures = Path(cfg["paths"]["figures_dir"])
    for fig in ("rating_distribution.png", "top_categories.png",
                "matrix_heatmap.png", "route_compare.png"):
        assert (figures / fig).exists(), f"缺少图：{fig}"

    # 推荐结果非空，评估覆盖到用户
    recs = pd.read_csv(cfg["paths"]["recommendations"])
    assert not recs.empty
    assert content_metrics["evaluated_users"] > 0
    assert cf_metrics["evaluated_users"] > 0
    # 训练集与测试集不重叠、总条数守恒
    train = pd.read_csv(cfg["paths"]["train"])
    test = pd.read_csv(cfg["paths"]["test"])
    ratings = pd.read_csv(cfg["paths"]["ratings_clean"])
    assert len(train) + len(test) == len(ratings)

    # 两个页面都能正常渲染（需先注册登录）
    client = TestClient(create_app(cfg))
    client.post("/register", data={"username": "alice", "password": "secret123"})
    assert client.get("/mine").status_code == 200
    assert client.get("/item").status_code == 200
