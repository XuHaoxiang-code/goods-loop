"""功能 20、21：FastAPI 两个页面，数据来自 report/rec.db 与 item_sim.csv。

新增用户模块（注册 / 登录）：未登录时 /mine 与 /item 会被重定向到 /login。
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse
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
from pricing import load_prices

# 模板与静态资源放在项目根目录下（web.py 位于 src/，所以上溯一级）
ROOT = Path(__file__).resolve().parents[1]

# 下单页展示的常见支付方式（演示环境不接入真实支付）
PAYMENT_METHODS = ["微信支付", "支付宝", "银行卡", "校园一卡通", "货到付款"]

# 二手物品通常只有一件，购物车数量上限为 1（数量控件保留但不允许增加）
CART_MAX_QUANTITY = 1

# 商品卡片没有真实图片，用分类表情 + 渐变底色模拟商品图
CATEGORY_EMOJI = {
    "图书": "📚",
    "数码": "💻",
    "服饰": "👕",
    "运动": "🏀",
    "生活": "🧺",
    "美妆": "💄",
    "文具": "✏️",
    "电器": "🔌",
}

# 推荐来源的中文说明，用于推荐列表展示
METHOD_LABELS = {
    "content": "内容推荐",
    "usercf": "协同过滤",
    "both": "双路命中",
    "popular": "热门兜底",
}


def create_app(cfg: dict) -> FastAPI:
    """创建 FastAPI 应用：注册 / 登录 + 受登录保护的 /mine 与 /item。"""
    app = FastAPI(title="校园好物循环智能推荐系统")
    templates = Jinja2Templates(directory=str(ROOT / "templates"))
    templates.env.globals["category_emoji"] = CATEGORY_EMOJI
    templates.env.globals["method_labels"] = METHOD_LABELS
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

    def ensure_cart_schema() -> None:
        """兼容旧数据库：为购物车 / 订单明细表补上 quantity 列。"""
        conn = connect()
        try:
            for table in ("cart_items", "order_items"):
                columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
                if columns and "quantity" not in columns:
                    conn.execute(
                        f"ALTER TABLE {table} ADD COLUMN quantity INTEGER NOT NULL DEFAULT 1"
                    )
            conn.commit()
        finally:
            conn.close()

    ensure_cart_schema()

    def require_login(request: Request) -> RedirectResponse | None:
        """未登录则返回跳转到 /login 的响应；已登录返回 None。"""
        if current_user(request) is None:
            return RedirectResponse(url="/login", status_code=303)
        return None

    def cart_count(conn: sqlite3.Connection, username: str | None) -> int:
        """当前账号购物车内的物品件数，用于各页面顶部角标。"""
        if username is None:
            return 0
        row = conn.execute(
            "SELECT COUNT(*) FROM cart_items WHERE username = ?", (username,)
        ).fetchone()
        return row[0] if row else 0

    # 启动时加载折扣定价表：item_id → 现价 / 折扣率 / 成色等
    price_rows = load_prices(cfg)
    price_lookup = {
        str(row.item_id): {
            "price_current": float(row.price_current),
            "discount_rate": float(row.discount_rate),
            "condition": str(row.condition),
            "used_months": int(row.used_months),
            "bought_at": str(row.bought_at),
            "condition_factor": float(row.condition_factor),
            "usage_factor": float(row.usage_factor),
            "age_factor": float(row.age_factor),
        }
        for row in price_rows.itertuples(index=False)
    } if not price_rows.empty else {}

    def price_fields(item_id: str, price_orig: float) -> dict:
        """物品的现价信息；定价表缺失该物品时退回原价、折扣率 1.0。"""
        info = price_lookup.get(str(item_id))
        if info is None:
            return {
                "price_current": float(price_orig or 0.0),
                "discount_rate": 1.0,
                "condition": "未知",
                "used_months": 0,
                "bought_at": "-",
                "condition_factor": 1.0,
                "usage_factor": 1.0,
                "age_factor": 1.0,
            }
        return info

    def with_prices(records: list[dict]) -> list[dict]:
        """给物品记录补上现价相关字段（原价保留为 price_orig）。"""
        for rec in records:
            rec.update(price_fields(rec["item_id"], rec["price_orig"]))
        return records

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
            count = cart_count(conn, current_user(request))
        finally:
            conn.close()

        return templates.TemplateResponse(
            request,
            "search.html",
            {
                "q": q,
                "category": category,
                "categories": categories,
                "results": with_prices(results.to_dict("records")),
                "cart_count": count,
                "current_user": current_user(request),
            },
        )

    # ============ 购物车 ============
    @app.post("/cart/add")
    def cart_add(request: Request, item_id: str = Form("")):
        """把物品加入当前账号的购物车（重复加入不会产生多条）。

        前端 fetch 提交时返回最新角标数量，避免重复点击导致角标虚增。
        """
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        username = current_user(request)
        added = False
        conn = connect()
        try:
            exists = conn.execute(
                "SELECT 1 FROM items WHERE item_id = ?", (item_id,)
            ).fetchone()
            if exists:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO cart_items (username, item_id, created_at) "
                    "VALUES (?, ?, ?)",
                    (username, item_id, datetime.now().isoformat(timespec="seconds")),
                )
                added = cur.rowcount == 1
                conn.commit()
            count = cart_count(conn, username)
        finally:
            conn.close()

        if request.headers.get("x-requested-with") == "fetch":
            return JSONResponse({"ok": True, "added": added, "count": count})
        return RedirectResponse(url="/cart", status_code=303)

    @app.post("/cart/remove")
    def cart_remove(request: Request, item_id: str = Form("")):
        """从购物车移除某件物品。"""
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        username = current_user(request)
        conn = connect()
        try:
            conn.execute(
                "DELETE FROM cart_items WHERE username = ? AND item_id = ?",
                (username, item_id),
            )
            conn.commit()
        finally:
            conn.close()
        return RedirectResponse(url="/cart", status_code=303)

    @app.post("/cart/quantity")
    def cart_quantity(request: Request, item_id: str = Form(""), quantity: int = Form(1)):
        """修改购物车数量：二手物品仅此一件，数量被限制在 1 ~ CART_MAX_QUANTITY。"""
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        qty = max(1, min(int(quantity), CART_MAX_QUANTITY))
        conn = connect()
        try:
            conn.execute(
                "UPDATE cart_items SET quantity = ? WHERE username = ? AND item_id = ?",
                (qty, current_user(request), item_id),
            )
            conn.commit()
        finally:
            conn.close()
        return RedirectResponse(url="/cart", status_code=303)

    @app.get("/cart")
    def cart_page(request: Request):
        """购物车页：列出物品、合计金额，并提供支付方式选择与下单入口。"""
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        username = current_user(request)
        conn = connect()
        try:
            items = pd.read_sql_query(
                "SELECT c.item_id, c.quantity, i.title, i.category, i.price_orig, i.tags "
                "FROM cart_items c JOIN items i ON c.item_id = i.item_id "
                "WHERE c.username = ? ORDER BY c.created_at DESC, c.cart_id DESC",
                conn,
                params=(username,),
            )
        finally:
            conn.close()

        items = with_prices(items.to_dict("records"))
        total = round(
            float(sum(item["price_current"] * int(item["quantity"]) for item in items)), 2
        )
        return templates.TemplateResponse(
            request,
            "cart.html",
            {
                "items": items,
                "total": total,
                "payment_methods": PAYMENT_METHODS,
                "cart_count": len(items),
                "current_user": username,
            },
        )

    # ============ 下单（不接入真实支付） ============
    @app.post("/order/create")
    def order_create(request: Request, payment_method: str = Form("")):
        """用购物车内容生成订单：仅记录所选支付方式，不做真实扣款。"""
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        username = current_user(request)
        method = payment_method if payment_method in PAYMENT_METHODS else PAYMENT_METHODS[0]

        conn = connect()
        try:
            items = pd.read_sql_query(
                "SELECT c.item_id, c.quantity, i.title, i.price_orig FROM cart_items c "
                "JOIN items i ON c.item_id = i.item_id WHERE c.username = ?",
                conn,
                params=(username,),
            )
            if items.empty:
                return RedirectResponse(url="/cart", status_code=303)
            cart_items = with_prices(items.to_dict("records"))
            # 下单按折后现价结算，金额 = 现价 × 数量
            total = round(
                float(
                    sum(item["price_current"] * int(item["quantity"]) for item in cart_items)
                ),
                2,
            )
            cur = conn.execute(
                "INSERT INTO orders (username, total_amount, payment_method, status, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    username,
                    total,
                    method,
                    "待支付",
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            order_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO order_items (order_id, item_id, title, price, quantity) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        order_id,
                        item["item_id"],
                        item["title"],
                        item["price_current"],
                        int(item["quantity"]),
                    )
                    for item in cart_items
                ],
            )
            conn.execute("DELETE FROM cart_items WHERE username = ?", (username,))
            conn.commit()
        finally:
            conn.close()
        return RedirectResponse(url=f"/orders/{order_id}", status_code=303)

    @app.get("/orders")
    def orders_page(request: Request):
        """当前账号的订单列表。"""
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        username = current_user(request)
        conn = connect()
        try:
            orders = pd.read_sql_query(
                "SELECT o.order_id, o.total_amount, o.payment_method, o.status, o.created_at, "
                "COALESCE(SUM(oi.quantity), 0) AS item_count "
                "FROM orders o LEFT JOIN order_items oi ON o.order_id = oi.order_id "
                "WHERE o.username = ? GROUP BY o.order_id ORDER BY o.order_id DESC",
                conn,
                params=(username,),
            )
            count = cart_count(conn, username)
        finally:
            conn.close()

        return templates.TemplateResponse(
            request,
            "orders.html",
            {
                "orders": orders.to_dict("records"),
                "cart_count": count,
                "current_user": username,
            },
        )

    @app.get("/orders/{order_id}")
    def order_detail(request: Request, order_id: int):
        """订单详情：物品明细、合计、所选支付方式与订单状态。"""
        redirect = require_login(request)
        if redirect is not None:
            return redirect
        username = current_user(request)
        conn = connect()
        try:
            order = conn.execute(
                "SELECT order_id, total_amount, payment_method, status, created_at "
                "FROM orders WHERE order_id = ? AND username = ?",
                (order_id, username),
            ).fetchone()
            if order is None:
                return templates.TemplateResponse(
                    request,
                    "order_detail.html",
                    {
                        "order": None,
                        "items": [],
                        "cart_count": cart_count(conn, username),
                        "current_user": username,
                    },
                    status_code=404,
                )
            items = pd.read_sql_query(
                "SELECT oi.item_id, oi.title, oi.price, oi.quantity FROM order_items oi "
                "WHERE oi.order_id = ? ORDER BY oi.item_id",
                conn,
                params=(order_id,),
            )
            count = cart_count(conn, username)
        finally:
            conn.close()

        return templates.TemplateResponse(
            request,
            "order_detail.html",
            {
                "order": {
                    "order_id": order[0],
                    "total_amount": order[1],
                    "payment_method": order[2],
                    "status": order[3],
                    "created_at": order[4],
                },
                "items": items.to_dict("records"),
                "cart_count": count,
                "current_user": username,
            },
        )

    @app.get("/mine")
    def mine(
        request: Request,
        user_id: str | None = None,
        category: str = "",
        sort: str = "score",
    ):
        """功能 20：某用户的评分记录 + Top-N 推荐及理由，支持分类筛选与排序。"""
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
                "SELECT rec.item_id, i.title, i.category, i.price_orig, i.tags, "
                "rec.score, rec.method, rec.reason "
                "FROM recommendations rec JOIN items i ON rec.item_id = i.item_id "
                "WHERE rec.user_id = ? ORDER BY rec.score DESC, rec.item_id LIMIT ?",
                conn,
                params=(user_id, cfg["recommend"]["top_n"]) if user_id is not None else None,
            )
            count = cart_count(conn, current_user(request))
        finally:
            conn.close()

        records = with_prices(recs.to_dict("records"))
        categories = sorted({rec["category"] for rec in records})
        category = category.strip()
        if category:
            records = [rec for rec in records if rec["category"] == category]
        if sort == "price_asc":
            records.sort(key=lambda rec: rec["price_current"])
        elif sort == "price_desc":
            records.sort(key=lambda rec: rec["price_current"], reverse=True)
        else:
            sort = "score"
            records.sort(key=lambda rec: rec["score"], reverse=True)

        return templates.TemplateResponse(
            request,
            "mine.html",
            {
                "user_id": user_id,
                "all_users": all_users,
                "history": history.to_dict("records"),
                "recs": records,
                "categories": categories,
                "category": category,
                "sort": sort,
                "cart_count": count,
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
            count = cart_count(conn, current_user(request))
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
                        "SELECT item_id, title, category, price_orig, tags "
                        f"FROM items WHERE item_id IN ({placeholders})",
                        conn,
                        params=tuple(ids),
                    )
                finally:
                    conn.close()
                sim_df = sim_df.merge(
                    titles, left_on="similar_item_id", right_on="item_id", how="left"
                )
                records = sim_df[
                    ["similar_item_id", "title", "category", "price_orig", "tags", "similarity"]
                ].to_dict("records")
                for rec in records:
                    rec["item_id"] = rec.pop("similar_item_id")
                similar = with_prices(records)

        return templates.TemplateResponse(
            request,
            "item.html",
            {
                "item_id": item_id,
                "info": info_rec,
                "stats": stats_rec,
                "similar": similar,
                "price": price_fields(item_id, info_rec["price_orig"]) if info_rec else None,
                "cart_count": count,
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
