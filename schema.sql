-- 功能 18：SQLite 建库脚本（由 src/db.py 读取执行）

DROP TABLE IF EXISTS users;
CREATE TABLE users (
    user_id TEXT PRIMARY KEY,
    age     INTEGER,
    gender  TEXT,
    occupation TEXT
);

DROP TABLE IF EXISTS items;
CREATE TABLE items (
    item_id  TEXT PRIMARY KEY,
    item_name TEXT,
    category TEXT,
    price    REAL
);

DROP TABLE IF EXISTS ratings (
    user_id  TEXT NOT NULL,
    item_id  TEXT NOT NULL,
    rating   REAL NOT NULL,
    timestamp INTEGER,
    PRIMARY KEY (user_id, item_id)
);

DROP TABLE IF EXISTS recommendations;
CREATE TABLE recommendations (
    user_id  TEXT NOT NULL,
    item_id  TEXT NOT NULL,
    score    REAL,
    reason   TEXT,
    PRIMARY KEY (user_id, item_id)
);
