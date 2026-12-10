"""用户模块测试：注册 / 登录 / 登录门禁 / 登出 / 密码安全。"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from db import init_db
from web import create_app


def build_app(tmp_path: Path) -> tuple[TestClient, dict]:
    cfg = {
        "paths": {
            "db_path": str(tmp_path / "rec.db"),
            "schema": str(ROOT / "schema.sql"),
            "item_sim": str(tmp_path / "item_sim.csv"),
        },
        "recommend": {"top_n": 10, "similar_items": 6},
        "web": {
            "session_secret": "test-secret",
            "auth": {"username_min": 3, "username_max": 20, "password_min": 6},
        },
    }
    users = pd.DataFrame(
        {"user_id": ["U1"], "name": ["甲"], "college": ["x"],
         "dorm_building": ["1"], "grade": ["大一"]}
    )
    items = pd.DataFrame(
        {"item_id": ["I1"], "title": ["t"], "category": ["c"], "price_orig": [1.0],
         "tags": ["x"], "published_at": ["2026-01-01"]}
    )
    ratings = pd.DataFrame(
        {"rating_id": [1], "user_id": ["U1"], "item_id": ["I1"], "rating": [5],
         "behavior": ["浏览"], "created_at": ["2026-01-01"]}
    )
    recs = pd.DataFrame(
        {"user_id": ["U1"], "item_id": ["I1"], "score": [1.0],
         "method": ["content"], "reason": ["r"]}
    )
    init_db(
        cfg,
        {"users": users, "items": items, "ratings": ratings, "recommendations": recs},
    )
    return TestClient(create_app(cfg)), cfg


def test_register_page_renders(tmp_path):
    client, _ = build_app(tmp_path)
    resp = client.get("/register")
    assert resp.status_code == 200
    assert "注册" in resp.text


def test_register_success_auto_login(tmp_path):
    client, cfg = build_app(tmp_path)
    resp = client.post(
        "/register",
        data={"username": "alice", "password": "secret123"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/mine"
    # 注册后自动登录，可访问受保护页面
    assert client.get("/mine").status_code == 200
    # 账号已入库，且密码字段中不含明文
    conn = sqlite3.connect(cfg["paths"]["db_path"])
    row = conn.execute(
        "SELECT username, password_hash, salt FROM accounts WHERE username = ?",
        ("alice",),
    ).fetchone()
    conn.close()
    assert row is not None
    assert "secret123" not in "".join(row)


def test_register_duplicate_username(tmp_path):
    client, _ = build_app(tmp_path)
    client.post("/register", data={"username": "bob", "password": "secret123"})
    resp = client.post("/register", data={"username": "bob", "password": "other456"})
    assert resp.status_code == 400
    assert "已被注册" in resp.text


def test_register_weak_username(tmp_path):
    client, _ = build_app(tmp_path)
    resp = client.post("/register", data={"username": "ab", "password": "secret123"})
    assert resp.status_code == 400


def test_register_weak_password(tmp_path):
    client, _ = build_app(tmp_path)
    resp = client.post("/register", data={"username": "carol", "password": "123"})
    assert resp.status_code == 400
    assert "密码" in resp.text


def test_login_page_renders(tmp_path):
    client, _ = build_app(tmp_path)
    resp = client.get("/login")
    assert resp.status_code == 200


def test_login_wrong_password(tmp_path):
    client, _ = build_app(tmp_path)
    client.post("/register", data={"username": "dave", "password": "secret123"})
    client.get("/logout")  # 清除自动登录的会话
    resp = client.post("/login", data={"username": "dave", "password": "wrong"})
    assert resp.status_code == 401
    assert "用户名或密码错误" in resp.text


def test_login_success(tmp_path):
    client, _ = build_app(tmp_path)
    client.post("/register", data={"username": "erin", "password": "secret123"})
    client.get("/logout")
    resp = client.post(
        "/login",
        data={"username": "erin", "password": "secret123"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert client.get("/mine").status_code == 200


def test_guard_redirects_unauthenticated(tmp_path):
    client, _ = build_app(tmp_path)
    for path in ("/mine", "/item"):
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 303
        assert resp.headers["location"] == "/login"


def test_logout_clears_session(tmp_path):
    client, _ = build_app(tmp_path)
    client.post("/register", data={"username": "frank", "password": "secret123"})
    assert client.get("/mine").status_code == 200
    client.get("/logout")
    resp = client.get("/mine", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"


def test_logged_in_user_redirected_from_login_page(tmp_path):
    client, _ = build_app(tmp_path)
    client.post("/register", data={"username": "grace", "password": "secret123"})
    resp = client.get("/login", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/mine"
