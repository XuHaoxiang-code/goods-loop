-- 功能 18：SQLite 建库脚本（由 src/db.py 读取执行）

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
