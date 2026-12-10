"""用户模块：注册 / 登录的密码哈希、账号读写与会话管理。

设计要点：
- 密码用 PBKDF2-HMAC-SHA256 + 每账号独立盐哈希存储，绝不存明文。
- 账号表 accounts 与推荐数据集的 users 表相互独立：账号只是“登录门禁”，
  登录后仍从下拉框选择 U0001~Uxxxx 查看推荐。
- 会话用 FastAPI 的 SessionMiddleware（签名 cookie），本模块只负责读写。
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import datetime

from fastapi import Request

PBKDF2_ITERATIONS = 100_000
SESSION_KEY = "username"


# ============ 密码哈希 ============
def hash_password(password: str) -> tuple[str, str]:
    """返回 (哈希十六进制, 盐十六进制)，盐每个账号独立生成。"""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return digest.hex(), salt.hex()


def verify_password(password: str, password_hash: str, salt: str) -> bool:
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS
    )
    return digest.hex() == password_hash


# ============ 输入校验 ============
def validate_credentials(username: str, password: str, cfg: dict) -> str | None:
    """合法返回 None，否则返回中文错误提示。"""
    auth_cfg = cfg.get("web", {}).get("auth", {})
    uname_min = auth_cfg.get("username_min", 3)
    uname_max = auth_cfg.get("username_max", 20)
    pwd_min = auth_cfg.get("password_min", 6)

    username = (username or "").strip()
    if not username:
        return "用户名不能为空"
    if len(username) < uname_min or len(username) > uname_max:
        return f"用户名长度需在 {uname_min}-{uname_max} 位之间"
    if not password or len(password) < pwd_min:
        return f"密码至少 {pwd_min} 位"
    return None


# ============ 账号读写 ============
def get_account(conn: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    conn.row_factory = sqlite3.Row
    return conn.execute(
        "SELECT account_id, username, password_hash, salt FROM accounts WHERE username = ?",
        (username,),
    ).fetchone()


def create_account(conn: sqlite3.Connection, username: str, password: str) -> str | None:
    """创建账号。成功返回 None，失败（用户名重复）返回错误提示。"""
    username = username.strip()
    if get_account(conn, username) is not None:
        return "该用户名已被注册"
    password_hash, salt = hash_password(password)
    try:
        conn.execute(
            "INSERT INTO accounts (username, password_hash, salt, created_at) "
            "VALUES (?, ?, ?, ?)",
            (username, password_hash, salt, datetime.now().isoformat(timespec="seconds")),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return "该用户名已被注册"
    return None


def authenticate(conn: sqlite3.Connection, username: str, password: str) -> bool:
    row = get_account(conn, username)
    if row is None:
        return False
    return verify_password(password, row["password_hash"], row["salt"])


# ============ 会话 ============
def login(request: Request, username: str) -> None:
    request.session[SESSION_KEY] = username


def logout(request: Request) -> None:
    request.session.clear()


def current_user(request: Request) -> str | None:
    return request.session.get(SESSION_KEY)
