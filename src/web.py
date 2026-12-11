"""功能 20、21：FastAPI 两个页面，数据来自 report/rec.db 与 item_sim.csv。

新增用户模块（注册 / 登录）：未登录时 /mine 与 /item 会被重定向到 /login。
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from auth import (
    authenticate,
    create_account,
    current_user,
    validate_credentials,
)
from auth import (
    login as auth_login,
)
from auth import (
    logout as auth_logout,
)

# 模板与静态资源放在项目根目录下（web.py 位于 src/，所以上溯一级）
ROOT = Path(__file__).resolve().parents[1]


def create_app(cfg: dict) -> FastAPI:
    """创建 FastAPI 应用：注册 / 登录 + 受登录保护的 /mine 与 /item。"""
    app = FastAPI(title="校园好物循环智能推荐系统")
    templates = Jinja2Templates(directory=str(ROOT / "templates"))
    app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")

    # 会话签名密钥：优先环境变量，其次配置文件，最后兜底（仅开发用）
    secret = (
        os.environ.get("GOODS_LOOP_SESSION_SECRET")
        or cfg.get("web", {}).get("session_secret")
        or "dev-insecure-secret"
    )
    app.add_middleware(SessionMiddleware, secret_key=secret, same_site="lax")

    def connect() -> sqlite3.Connection:
        return sqlite3.connect(cfg["paths"]["db_path"])

    def require_login(request: Request) -> RedirectResponse | None:
        """未登录则返回跳转到 /login 的响应；已登录返回 None。"""
        if current_user(request) is None:
            return RedirectResponse(url="/login", status_code=303)
        return None

    @app.get("/", include_in_schema=False)
    def index():
        return RedirectResponse(url="/mine", status_code=303)

    # ============ 用户模块：注册 / 登录 / 登出 ============
    @app.get("/login")
    def login_page(request: Request):
        if current_user(request) is not None:
            return RedirectResponse(url="/mine", status_code=303)
        return templates.TemplateResponse(
            request, "login.html", {"error": None, "username": "", "current_user": None}
        )

    @app.post("/login")
    def login_submit(request: Request, username: str = Form(""), password: str = Form("")):
        username = username.strip()
        conn = connect()
        try:
            ok = authenticate(conn, username, password)
        finally:
            conn.close()
        if not ok:
            return templates.TemplateResponse(
                request,
                "login.html",
                {"error": "用户名或密码错误", "username": username, "current_user": None},
                status_code=401,
            )
        auth_login(request, username)
        return RedirectResponse(url="/mine", status_code=303)

    @app.get("/register")
    def register_page(request: Request):
        if current_user(request) is not None:
            return RedirectResponse(url="/mine", status_code=303)
        return templates.TemplateResponse(
            request, "register.html", {"error": None, "username": "", "current_user": None}
        )

    @app.post("/register")
    def register_submit(
        request: Request, username: str = Form(""), password: str = Form("")
    ):
        error = validate_credentials(username, password, cfg)
        if error is None:
            conn = connect()
            try:
                error = create_account(conn, username, password)
            finally:
                conn.close()
        if error is not None:
            return templates.TemplateResponse(
                request,
                "register.html",
                {"error": error, "username": username.strip(), "current_user": None},
                status_code=400,
            )
        # 注册成功后自动登录
        auth_login(request, username.strip())
        return RedirectResponse(url="/mine", status_code=303)

    @app.get("/logout")
    def logout_submit(request: Request):
        auth_logout(request)
        return RedirectResponse(url="/login", status_code=303)

    # ============ 受登录保护的业务页面 ============
    # ============ 物品搜索 ============
    @app.get("/search")
    def search(request: Request, q: str = "", category: str = ""):
        """按关键词搜索物品：匹配物品名称、标签与分类，也可按分类精确筛选。"""
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        q = q.strip()
        category = category.strip()
        conn = connect()
        try:
            categories = [
                r[0] for r in conn.execute("SELECT DISTINCT category FROM items ORDER BY category")
            ]
            sql = (
                "SELECT i.item_id, i.title, i.category, i.price_orig, i.tags, i.published_at, "
                "COUNT(r.rating_id) AS rating_count, ROUND(AVG(r.rating), 2) AS avg_rating "
                "FROM items i LEFT JOIN ratings r ON r.item_id = i.item_id"
            )
            conds: list[str] = []
            params: list[str] = []
            if q:
                conds.append("(i.title LIKE ? OR i.category LIKE ? OR i.tags LIKE ?)")
                like = f"%{q}%"
                params += [like, like, like]
            if category:
                conds.append("i.category = ?")
                params.append(category)
            if conds:
                sql += " WHERE " + " AND ".join(conds)
            sql += " GROUP BY i.item_id ORDER BY i.category, i.item_id"
            results = pd.read_sql_query(sql, conn, params=tuple(params) if params else None)
        finally:
            conn.close()

        return templates.TemplateResponse(
            request,
            "search.html",
            {
                "q": q,
                "category": category,
                "categories": categories,
                "results": results.to_dict("records"),
                "current_user": current_user(request),
            },
        )

    @app.get("/mine")
    def mine(request: Request, user_id: str | None = None):
        """功能 20：某用户的评分记录 + Top-N 推荐及理由。"""
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        conn = connect()
        try:
            if user_id is None:
                row = conn.execute("SELECT user_id FROM users ORDER BY user_id LIMIT 1").fetchone()
                user_id = row[0] if row else None
            all_users = [r[0] for r in conn.execute("SELECT user_id FROM users ORDER BY user_id")]

            history = pd.read_sql_query(
                "SELECT i.item_id, i.title, i.category, r.rating, r.behavior, r.created_at "
                "FROM ratings r JOIN items i ON r.item_id = i.item_id "
                "WHERE r.user_id = ? ORDER BY r.created_at DESC LIMIT 30",
                conn,
                params=(user_id,) if user_id is not None else None,
            )
            recs = pd.read_sql_query(
                "SELECT rec.item_id, i.title, i.category, rec.score, rec.method, rec.reason "
                "FROM recommendations rec JOIN items i ON rec.item_id = i.item_id "
                "WHERE rec.user_id = ? ORDER BY rec.score DESC, rec.item_id LIMIT ?",
                conn,
                params=(user_id, cfg["recommend"]["top_n"]) if user_id is not None else None,
            )
        finally:
            conn.close()

        return templates.TemplateResponse(
            request,
            "mine.html",
            {
                "user_id": user_id,
                "all_users": all_users,
                "history": history.to_dict("records"),
                "recs": recs.to_dict("records"),
                "current_user": current_user(request),
            },
        )

    @app.get("/item")
    def item(request: Request, item_id: str | None = None):
        """功能 21：物品信息、评分统计，以及相似度最高的若干件相似物品。"""
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        conn = connect()
        try:
            if item_id is None:
                row = conn.execute("SELECT item_id FROM items ORDER BY item_id LIMIT 1").fetchone()
                item_id = row[0] if row else None
            info = pd.read_sql_query(
                "SELECT item_id, title, category, price_orig, tags, published_at "
                "FROM items WHERE item_id = ?",
                conn,
                params=(item_id,) if item_id is not None else None,
            )
            stats = pd.read_sql_query(
                "SELECT COUNT(*) AS rating_count, ROUND(AVG(rating), 4) AS avg_rating "
                "FROM ratings WHERE item_id = ?",
                conn,
                params=(item_id,) if item_id is not None else None,
            )
        finally:
            conn.close()

        info_rec = info.iloc[0].to_dict() if not info.empty else None
        stats_rec = (
            stats.iloc[0].to_dict()
            if not stats.empty
            else {"rating_count": 0, "avg_rating": None}
        )

        similar: list[dict] = []
        sim_path = Path(cfg["paths"]["item_sim"])
        if sim_path.exists() and info_rec is not None:
            sim_df = pd.read_csv(
                sim_path, dtype={"item_id": str, "similar_item_id": str}
            )
            sim_df = (
                sim_df[sim_df["item_id"] == item_id]
                .sort_values("similarity", ascending=False)
                .head(cfg["recommend"]["similar_items"])
            )
            if not sim_df.empty:
                ids = sim_df["similar_item_id"].tolist()
                placeholders = ",".join(["?"] * len(ids))
                conn = connect()
                try:
                    titles = pd.read_sql_query(
                        f"SELECT item_id, title FROM items WHERE item_id IN ({placeholders})",
                        conn,
                        params=tuple(ids),
                    )
                finally:
                    conn.close()
                sim_df = sim_df.merge(
                    titles, left_on="similar_item_id", right_on="item_id", how="left"
                )
                similar = sim_df[["similar_item_id", "title", "similarity"]].to_dict("records")

        return templates.TemplateResponse(
            request,
            "item.html",
            {
                "item_id": item_id,
                "info": info_rec,
                "stats": stats_rec,
                "similar": similar,
                "current_user": current_user(request),
            },
        )

    return app


if __name__ == "__main__":
    # 功能 20、21 自测入口：uv run python src/web.py
    # 注意：需要先跑过 main.py 生成 rec.db
    import uvicorn

    from load import load_config

    config = load_config()
    uvicorn.run(create_app(config), host=config["web"]["host"], port=config["web"]["port"])
