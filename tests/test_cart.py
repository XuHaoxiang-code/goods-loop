"""购物车与下单模块的单元测试：接口行为 + 数据库落库结果。

覆盖点：
- 加入购物车（有效物品 / 不存在物品 / 重复加入去重）、移除物品
- 购物车合计金额、按账号隔离、顶部角标件数
- 下单：支付方式展示、各支付方式落库、非法支付方式回落、空购物车不下单
- 订单：列表、详情、按账号隔离（越权访问 404）、下单后清空购物车
- 未登录访问购物车 / 订单相关路由一律 303 跳转登录页
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from db import init_db
from web import PAYMENT_METHODS, create_app


def make_cfg(tmp_path: Path) -> dict:
    return {
        "paths": {
            "db_path": str(tmp_path / "rec.db"),
            "schema": str(ROOT / "schema.sql"),
            "item_sim": str(tmp_path / "item_sim.csv"),
        },
        "recommend": {"top_n": 10, "similar_items": 6},
    }


def seed_db(cfg: dict) -> None:
    """写入 2 个数据集用户、3 件物品与少量评分，足够驱动购物车与下单。"""
    users = pd.DataFrame(
        {"user_id": ["U1", "U2"], "name": ["甲", "乙"], "college": ["信息院", "商学院"],
         "dorm_building": ["1栋", "2栋"], "grade": ["大一", "大二"]})
    items = pd.DataFrame(
        {"item_id": ["I1", "I2", "I3"], "title": ["数据结构", "考研英语", "衣架"],
         "category": ["图书", "图书", "生活"], "price_orig": [20.0, 35.0, 15.5],
         "tags": ["考研;二手", "考研", "生活"],
         "published_at": ["2026-09-01", "2026-09-02", "2026-09-03"]})
    ratings = pd.DataFrame(
        {"rating_id": [1, 2], "user_id": ["U1", "U2"], "item_id": ["I1", "I2"],
         "rating": [5, 4], "behavior": ["成交", "收藏"],
         "created_at": ["2026-09-10", "2026-09-11"]})
    recommendations = pd.DataFrame(
        {"user_id": ["U1"], "item_id": ["I2"], "score": [1.0], "method": ["content"],
         "reason": ["你给《数据结构》打了5分"]})
    init_db(cfg, {"users": users, "items": items, "ratings": ratings,
                  "recommendations": recommendations})
    pd.DataFrame({"item_id": ["I1"], "similar_item_id": ["I2"], "similarity": [0.6]}).to_csv(
        cfg["paths"]["item_sim"], index=False
    )


def login_client(cfg: dict, username: str = "alice", password: str = "secret123") -> TestClient:
    """注册并登录一个账号，返回保持 cookie 的 TestClient。"""
    client = TestClient(create_app(cfg))
    resp = client.post(
        "/register",
        data={"username": username, "password": password},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    return client


def fetch_rows(cfg: dict, sql: str, params: tuple = ()) -> list[tuple]:
    conn = sqlite3.connect(cfg["paths"]["db_path"])
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


@pytest.fixture()
def cfg(tmp_path: Path) -> dict:
    config = make_cfg(tmp_path)
    seed_db(config)
    return config


# ============ 购物车 ============
def test_add_valid_item_redirects_and_persists(cfg):
    client = login_client(cfg)
    resp = client.post("/cart/add", data={"item_id": "I1"}, follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/cart"
    rows = fetch_rows(cfg, "SELECT username, item_id FROM cart_items")
    assert rows == [("alice", "I1")]


def test_add_same_item_twice_keeps_single_row(cfg):
    client = login_client(cfg)
    client.post("/cart/add", data={"item_id": "I1"})
    client.post("/cart/add", data={"item_id": "I1"})
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM cart_items")[0][0] == 1
    assert client.get("/cart").text.count("数据结构") == 1


def test_add_unknown_item_is_ignored(cfg):
    client = login_client(cfg)
    resp = client.post("/cart/add", data={"item_id": "NOT_EXIST"}, follow_redirects=False)
    assert resp.status_code == 303
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM cart_items")[0][0] == 0
    assert "购物车还是空的" in client.get("/cart").text


def test_cart_total_amount_and_remove(cfg):
    client = login_client(cfg)
    for item_id in ("I1", "I2", "I3"):
        client.post("/cart/add", data={"item_id": item_id})

    page = client.get("/cart")
    assert "合计金额" in page.text
    assert "70.50" in page.text  # 20.00 + 35.00 + 15.50
    assert "共 3 件" in page.text

    client.post("/cart/remove", data={"item_id": "I2"})
    page = client.get("/cart")
    assert "考研英语" not in page.text
    assert "35.50" in page.text  # 20.00 + 15.50
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM cart_items")[0][0] == 2


def test_cart_isolated_between_accounts(cfg):
    alice = login_client(cfg, "alice")
    bob = login_client(cfg, "bob")
    alice.post("/cart/add", data={"item_id": "I1"})

    assert "数据结构" in alice.get("/cart").text
    assert "购物车还是空的" in bob.get("/cart").text
    # 鲍勃移除 alice 的物品不应生效
    bob.post("/cart/remove", data={"item_id": "I1"})
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM cart_items")[0][0] == 1


def test_cart_count_badge_on_pages(cfg):
    client = login_client(cfg)
    assert "购物车（" not in client.get("/mine").text  # 空车无角标
    client.post("/cart/add", data={"item_id": "I1"})
    assert "购物车（1）" in client.get("/mine").text
    assert "购物车（1）" in client.get("/search?q=数据结构").text
    assert "购物车（1）" in client.get("/item?item_id=I1").text


def test_cart_page_lists_all_payment_methods(cfg):
    client = login_client(cfg)
    client.post("/cart/add", data={"item_id": "I1"})
    page = client.get("/cart").text
    for method in PAYMENT_METHODS:
        assert method in page
    assert "不会跳转真实支付" in page  # 明确提示不接入真实支付


# ============ 下单 ============
@pytest.mark.parametrize("method", PAYMENT_METHODS)
def test_order_created_for_each_payment_method(cfg, method):
    client = login_client(cfg)
    client.post("/cart/add", data={"item_id": "I1"})
    client.post("/cart/add", data={"item_id": "I2"})

    resp = client.post("/order/create", data={"payment_method": method}, follow_redirects=False)
    assert resp.status_code == 303
    order_id = int(resp.headers["location"].rsplit("/", 1)[-1])

    order = fetch_rows(
        cfg,
        "SELECT username, total_amount, payment_method, status FROM orders WHERE order_id = ?",
        (order_id,),
    )[0]
    assert order == ("alice", 55.0, method, "待支付")

    detail = client.get(f"/orders/{order_id}")
    assert detail.status_code == 200
    assert method in detail.text
    assert "待支付" in detail.text
    assert "未接入真实支付渠道" in detail.text


def test_order_snapshots_items_and_clears_cart(cfg):
    client = login_client(cfg)
    client.post("/cart/add", data={"item_id": "I1"})
    client.post("/cart/add", data={"item_id": "I3"})
    resp = client.post("/order/create", data={"payment_method": "微信支付"}, follow_redirects=False)
    order_id = int(resp.headers["location"].rsplit("/", 1)[-1])

    items = fetch_rows(
        cfg,
        "SELECT item_id, title, price FROM order_items WHERE order_id = ? ORDER BY item_id",
        (order_id,),
    )
    assert items == [("I1", "数据结构", 20.0), ("I3", "衣架", 15.5)]
    # 下单后购物车清空，但物品与订单明细仍保留
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM cart_items")[0][0] == 0
    assert "购物车还是空的" in client.get("/cart").text
    assert "数据结构" in client.get(f"/orders/{order_id}").text


def test_order_with_empty_cart_creates_nothing(cfg):
    client = login_client(cfg)
    resp = client.post("/order/create", data={"payment_method": "支付宝"}, follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/cart"
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM orders")[0][0] == 0
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM order_items")[0][0] == 0


def test_order_invalid_payment_method_falls_back_to_first(cfg):
    client = login_client(cfg)
    client.post("/cart/add", data={"item_id": "I1"})
    resp = client.post(
        "/order/create", data={"payment_method": "比特币"}, follow_redirects=False
    )
    order_id = int(resp.headers["location"].rsplit("/", 1)[-1])
    method = fetch_rows(
        cfg, "SELECT payment_method FROM orders WHERE order_id = ?", (order_id,)
    )[0][0]
    assert method == PAYMENT_METHODS[0]


def test_orders_list_and_detail_isolated_between_accounts(cfg):
    alice = login_client(cfg, "alice")
    alice.post("/cart/add", data={"item_id": "I1"})
    resp = alice.post("/order/create", data={"payment_method": "支付宝"}, follow_redirects=False)
    order_id = int(resp.headers["location"].rsplit("/", 1)[-1])

    listing = alice.get("/orders").text
    assert f"#{order_id}" in listing
    assert "支付宝" in listing
    assert "待支付" in listing

    bob = login_client(cfg, "bob")
    assert "还没有订单" in bob.get("/orders").text  # 看不到别人的订单
    assert bob.get(f"/orders/{order_id}").status_code == 404
    assert "未找到该订单" in bob.get(f"/orders/{order_id}").text


def test_order_detail_not_found(cfg):
    client = login_client(cfg)
    resp = client.get("/orders/999")
    assert resp.status_code == 404
    assert "未找到该订单" in resp.text


# ============ 登录门禁 ============
def test_cart_and_order_routes_require_login(cfg):
    anonymous = TestClient(create_app(cfg))
    for path in ("/cart", "/orders", "/orders/1"):
        resp = anonymous.get(path, follow_redirects=False)
        assert resp.status_code == 303
        assert resp.headers["location"] == "/login"

    for path, data in (
        ("/cart/add", {"item_id": "I1"}),
        ("/cart/remove", {"item_id": "I1"}),
        ("/cart/quantity", {"item_id": "I1", "quantity": 2}),
        ("/order/create", {"payment_method": "支付宝"}),
    ):
        resp = anonymous.post(path, data=data, follow_redirects=False)
        assert resp.status_code == 303
        assert resp.headers["location"] == "/login"
    # 未登录的提交不应产生任何购物车 / 订单数据
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM cart_items")[0][0] == 0
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM orders")[0][0] == 0


# ============ 购物车数量（二手仅一件，封顶 1） ============


def test_cart_quantity_defaults_to_one(cfg):
    client = login_client(cfg)
    client.post("/cart/add", data={"item_id": "I1"})

    assert fetch_rows(cfg, "SELECT item_id, quantity FROM cart_items") == [("I1", 1)]
    page = client.get("/cart").text
    assert "二手物品通常只有一件" in page
    assert "仅剩 1 件" in page  # 数量控件的悬浮提示


def test_cart_quantity_is_capped_at_one(cfg):
    client = login_client(cfg)
    client.post("/cart/add", data={"item_id": "I1"})

    for quantity in (2, 5, 99):
        client.post("/cart/quantity", data={"item_id": "I1", "quantity": quantity})
        rows = fetch_rows(cfg, "SELECT quantity FROM cart_items WHERE item_id = 'I1'")
        assert rows == [(1,)]  # 二手物品数量封顶 1 件


def test_cart_quantity_never_below_one(cfg):
    client = login_client(cfg)
    client.post("/cart/add", data={"item_id": "I1"})
    client.post("/cart/quantity", data={"item_id": "I1", "quantity": 0})

    rows = fetch_rows(cfg, "SELECT quantity FROM cart_items WHERE item_id = 'I1'")
    assert rows == [(1,)]


def test_order_items_snapshot_quantity(cfg):
    client = login_client(cfg)
    client.post("/cart/add", data={"item_id": "I1"})
    resp = client.post(
        "/order/create", data={"payment_method": "支付宝"}, follow_redirects=False
    )
    assert resp.status_code == 303

    assert fetch_rows(cfg, "SELECT item_id, price, quantity FROM order_items") == [("I1", 20.0, 1)]
    detail = client.get(resp.headers["location"]).text
    assert "数量" in detail
    assert "小计" in detail


def test_cart_add_fetch_returns_deduped_count(cfg):
    """首页二次点击加入购物车：接口返回去重后的真实件数，角标不会虚增。"""
    client = login_client(cfg)
    headers = {"X-Requested-With": "fetch"}

    first = client.post("/cart/add", data={"item_id": "I1"}, headers=headers)
    assert first.status_code == 200
    assert first.json() == {"ok": True, "added": True, "count": 1}

    second = client.post("/cart/add", data={"item_id": "I1"}, headers=headers)
    assert second.status_code == 200
    assert second.json() == {"ok": True, "added": False, "count": 1}  # 重复加入件数不变
    assert fetch_rows(cfg, "SELECT COUNT(*) FROM cart_items")[0][0] == 1

    third = client.post("/cart/add", data={"item_id": "I2"}, headers=headers)
    assert third.json()["added"] is True
    assert third.json()["count"] == 2  # 加入不同物品才增加

