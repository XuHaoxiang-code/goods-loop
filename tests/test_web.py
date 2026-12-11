"""功能 20、21 的测试：两个 Web 页面用 TestClient 渲染校验。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from db import init_db
from web import create_app


def make_cfg(tmp_path: Path) -> dict:
    return {
        "paths": {
            "db_path": str(tmp_path / "rec.db"),
            "schema": str(ROOT / "schema.sql"),
            "item_sim": str(tmp_path / "item_sim.csv"),
        },
        "recommend": {"top_n": 10, "similar_items": 6},
    }


def build_db(tmp_path: Path) -> dict:
    cfg = make_cfg(tmp_path)
    users = pd.DataFrame(
        {"user_id": ["U1", "U2"], "name": ["甲", "乙"], "college": ["信息院", "商学院"],
         "dorm_building": ["1栋", "2栋"], "grade": ["大一", "大二"]})
    items = pd.DataFrame(
        {"item_id": ["I1", "I2", "I3"], "title": ["数据结构", "考研英语", "衣架"],
         "category": ["图书", "图书", "生活"], "price_orig": [20.0, 35.0, 15.0],
         "tags": ["考研;二手", "考研", "生活"],
         "published_at": ["2026-09-01", "2026-09-02", "2026-09-03"]})
    ratings = pd.DataFrame(
        {"rating_id": [1, 2, 3], "user_id": ["U1", "U1", "U2"], "item_id": ["I1", "I3", "I1"],
         "rating": [5, 3, 4], "behavior": ["成交", "浏览", "收藏"],
         "created_at": ["2026-09-10", "2026-09-11", "2026-09-12"]})
    recommendations = pd.DataFrame(
        {"user_id": ["U1", "U1"], "item_id": ["I2", "I3"], "score": [1.0, 0.8],
         "method": ["content", "usercf"],
         "reason": ["你给《数据结构》打了5分，这件与它标签相似", "3位同学给了它高分"]})
    init_db(cfg, {"users": users, "items": items, "ratings": ratings,
                  "recommendations": recommendations})

    pd.DataFrame({"item_id": ["I1", "I1"], "similar_item_id": ["I2", "I3"],
                  "similarity": [0.6, 0.3]}).to_csv(cfg["paths"]["item_sim"], index=False)
    return cfg


def authed_client(tmp_path: Path) -> TestClient:
    """注册一个账号并完成登录，返回已登录的 TestClient（cookie 自动保持）。"""
    client = TestClient(create_app(build_db(tmp_path)))
    resp = client.post(
        "/register",
        data={"username": "alice", "password": "secret123"},
        follow_redirects=False,
    )
    assert resp.status_code == 303  # 注册成功自动登录，跳转到 /mine
    return client


def test_mine_page_renders_history_and_recs(tmp_path):
    client = authed_client(tmp_path)
    resp = client.get("/mine?user_id=U1")
    assert resp.status_code == 200
    assert "数据结构" in resp.text  # 评分记录里的物品名
    assert "考研英语" in resp.text  # 推荐的物品名
    assert "content" in resp.text   # method 来源标记
    assert "你给《数据结构》打了5分" in resp.text  # 中文推荐理由


def test_mine_page_default_user_and_unknown_user(tmp_path):
    client = authed_client(tmp_path)
    assert client.get("/mine").status_code == 200  # 缺省参数不崩溃
    resp = client.get("/mine?user_id=NOPE")
    assert resp.status_code == 200
    assert "暂无推荐结果" in resp.text  # 未知用户友好提示


def test_item_page_renders_info_and_similar(tmp_path):
    client = authed_client(tmp_path)
    resp = client.get("/item?item_id=I1")
    assert resp.status_code == 200
    assert "数据结构" in resp.text      # 物品标题
    assert "评分人数" in resp.text      # 评分统计
    assert "考研英语" in resp.text      # 相似物品
    assert "相似度" in resp.text


def test_item_page_unknown_item(tmp_path):
    client = authed_client(tmp_path)
    resp = client.get("/item?item_id=XXXX")
    assert resp.status_code == 200
    assert "未找到该物品" in resp.text


def test_static_css_served(tmp_path):
    client = authed_client(tmp_path)
    assert client.get("/static/style.css").status_code == 200


def test_search_by_title_keyword(tmp_path):
    client = authed_client(tmp_path)
    resp = client.get("/search?q=数据结构")
    assert resp.status_code == 200
    assert "数据结构" in resp.text   # 命中的物品名
    assert "考研英语" not in resp.text  # 未命中的物品不出现


def test_search_by_category_keyword(tmp_path):
    client = authed_client(tmp_path)
    resp = client.get("/search?q=图书")
    assert resp.status_code == 200
    assert "数据结构" in resp.text
    assert "考研英语" in resp.text
    assert "衣架" not in resp.text


def test_search_by_category_filter(tmp_path):
    client = authed_client(tmp_path)
    resp = client.get("/search?category=生活")
    assert resp.status_code == 200
    assert "衣架" in resp.text
    assert "数据结构" not in resp.text


def test_search_no_result_and_login_gate(tmp_path):
    client = authed_client(tmp_path)
    resp = client.get("/search?q=不存在的物品")
    assert resp.status_code == 200
    assert "没有找到匹配的物品" in resp.text

    anonymous = TestClient(create_app(build_db(tmp_path)))
    assert anonymous.get("/search?q=数据结构", follow_redirects=False).status_code == 303


