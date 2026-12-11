-- 功能 18：SQLite 建库脚本（由 src/db.py 读取执行）

-- 注意：users/items/ratings/recommendations 四张表每次重建以保证数据干净；
-- accounts（登录账号）不随重建删除，注册信息需要持久化。
DROP TABLE IF EXISTS recommendations;
DROP TABLE IF EXISTS ratings;
DROP TABLE IF EXISTS items;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    user_id       TEXT PRIMARY KEY,
    name          TEXT,
    college       TEXT,
    dorm_building TEXT,
    grade         TEXT
);

CREATE TABLE items (
    item_id      TEXT PRIMARY KEY,
    title        TEXT,
    category     TEXT,
    price_orig   REAL,
    tags         TEXT,
    published_at TEXT
);

CREATE TABLE ratings (
    rating_id  INTEGER PRIMARY KEY,
    user_id    TEXT NOT NULL,
    item_id    TEXT NOT NULL,
    rating     REAL NOT NULL CHECK (rating >= 1 AND rating <= 5),
    behavior   TEXT,
    created_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users (user_id),
    FOREIGN KEY (item_id) REFERENCES items (item_id)
);

CREATE TABLE recommendations (
    user_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    score   REAL,
    method  TEXT,
    reason  TEXT,
    PRIMARY KEY (user_id, item_id)
);

-- 登录账号表（注册 / 登录用，不参与推荐计算）
CREATE TABLE IF NOT EXISTS accounts (
    account_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,        -- PBKDF2-HMAC-SHA256 哈希（十六进制）
    salt          TEXT NOT NULL,        -- 每个账号独立的盐（十六进制）
    created_at    TEXT NOT NULL
);

-- 购物车表（按登录账号隔离，同一账号同一物品只保留一条；二手物品数量恒为 1）
CREATE TABLE IF NOT EXISTS cart_items (
    cart_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    username   TEXT NOT NULL,
    item_id    TEXT NOT NULL,
    quantity   INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    UNIQUE (username, item_id)
);

-- 订单主表：只记录下单信息与所选支付方式，不涉及真实支付
CREATE TABLE IF NOT EXISTS orders (
    order_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT NOT NULL,
    total_amount   REAL NOT NULL,
    payment_method TEXT NOT NULL,
    status         TEXT NOT NULL,
    created_at     TEXT NOT NULL
);

-- 订单明细：下单时把购物车中的物品快照进来（含数量）
CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER NOT NULL,
    item_id  TEXT NOT NULL,
    title    TEXT,
    price    REAL,
    quantity INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (order_id) REFERENCES orders (order_id)
);
