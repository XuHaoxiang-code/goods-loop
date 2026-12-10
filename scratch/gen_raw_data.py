"""生成课堂练习用的模拟原始数据（一次性脚本，不进主线）。

产物：data/raw/users.csv、items.csv、ratings.csv
刻意注入缺失、重复、越界、写法不统一、孤儿引用等脏数据，供功能 1-3 使用。

运行：uv run python scratch/gen_raw_data.py
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

random.seed(2026)

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

SURNAMES = list("赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜")
GIVEN = list("伟芳娜敏静丽强磊军洋勇艳杰娟涛明超秀兰霞平刚桂英华玉萍红")
COLLEGES = ["计算机学院", "数据科学学院", "外国语学院", "机械工程学院", "经济管理学院"]
DORMS = [f"{i}栋" for i in range(1, 9)]
GRADES = ["大一", "大二", "大三", "大四"]
CATEGORIES = ["图书", "数码", "服饰", "运动", "生活", "美妆", "文具", "电器"]
CATEGORY_ALIAS = {"书籍": "图书", "书": "图书", "电子产品": "数码", "数码产品": "数码"}
TAG_POOL = [
    "考研", "四六级", "编程", "二手", "九成新", "包邮", "急出", "学长自用",
    "数码", "图书", "运动", "宿舍必备", "毕业清仓", "可小刀", "全新未拆",
]
BEHAVIORS = ["浏览", "浏览", "浏览", "收藏", "收藏", "成交"]


def build_users() -> list[list[str]]:
    rows = [["user_id", "name", "college", "dorm_building", "grade"]]
    for i in range(1, 311):
        uid = f"U{i:04d}"
        name = random.choice(SURNAMES) + random.choice(GIVEN) + random.choice(GIVEN)
        rows.append([uid, name, random.choice(COLLEGES), random.choice(DORMS), random.choice(GRADES)])

    # 缺失值
    rows[40][3] = ""      # U0039 缺宿舍楼
    rows[41][2] = ""      # U0040 缺学院
    rows[42][4] = ""      # U0041 缺年级

    # 写法不统一
    for idx, value in zip([50, 51, 52, 53, 54], ["1", "2026级", "Freshman", " 大二 ", "大3"]):
        rows[idx][4] = value

    # 重复 user_id（同一用户两条不同姓名）
    dup = rows[10].copy()
    dup[1] = "张重复"
    rows.append(dup)
    # 整行重复
    rows.append(rows[20].copy())
    return rows


def build_items() -> list[list[str]]:
    rows = [["item_id", "title", "category", "price_orig", "tags", "published_at"]]
    for i in range(1, 521):
        iid = f"I{i:04d}"
        category = random.choice(CATEGORIES)
        title = f"{category}好物 {i:04d} 学长自用"
        price = f"{random.uniform(10, 500):.2f}"
        tags = "；".join(random.sample(TAG_POOL, random.randint(1, 4)))
        date = f"2026-{random.randint(1, 9):02d}-{random.randint(1, 28):02d} 12:00:00"
        rows.append([iid, title, category, price, tags, date])

    # 缺失值
    for idx in (10, 11, 12):
        rows[idx][1] = ""            # 缺标题
    for idx in (20, 21):
        rows[idx][2] = ""            # 缺分类
    for idx in (30, 31, 32, 33):
        rows[idx][3] = ""            # 缺原价

    # 价格写法异常
    rows[40][3] = "99元"
    rows[41][3] = "-5"
    rows[42][3] = "免费"
    rows[43][3] = "abc"

    # 标签写法异常
    rows[50][4] = ""
    rows[51][4] = "图书；；考研"
    rows[52][4] = " 图书 ； 考研 "
    rows[53][4] = "二手;九成新;"

    # 日期格式不统一
    rows[60][5] = "2026/9/2 09:30"
    rows[61][5] = "2026年9月3日"
    rows[62][5] = "09/04/2026"
    rows[63][5] = "unknown"

    # 分类同义异写
    for idx, value in zip([70, 71, 72, 73], ["书籍", "书", "电子产品", "数码产品"]):
        rows[idx][2] = value

    # 重复 item_id 与整行重复
    dup = rows[80].copy()
    dup[1] = "重复商品标题"
    rows.append(dup)
    rows.append(rows[90].copy())
    return rows


def build_ratings() -> list[list[str]]:
    rows = [["rating_id", "user_id", "item_id", "rating", "behavior", "created_at"]]
    rid = 1
    pairs = set()
    while len(pairs) < 9000:
        uid = f"U{random.randint(1, 300):04d}"
        iid = f"I{random.randint(1, 500):04d}"
        if (uid, iid) in pairs:
            continue
        pairs.add((uid, iid))
        score = random.choices([1, 2, 3, 4, 5], weights=[1, 1, 2, 4, 5])[0]
        behavior = random.choice(BEHAVIORS)
        hour = random.randint(8, 22)
        date = f"2026-0{random.randint(1, 9)}-{random.randint(1, 28):02d} {hour:02d}:{random.randint(0, 59):02d}:00"
        rows.append([str(rid), uid, iid, str(score), behavior, date])
        rid += 1

    # 评分列脏值
    dirty_ratings = ["五分", "10", "-1", "", " 4 "]
    for idx, value in zip([5, 7, 9, 11, 13], dirty_ratings):
        rows[idx][3] = value

    # 行为列脏值
    rows[15][4] = "购买"
    rows[17][4] = "收藏 "
    rows[19][4] = ""

    # 同一 (user_id, item_id) 重复评分
    for base in (20, 25, 30, 35, 40):
        dup = rows[base].copy()
        dup[0] = str(rid)
        dup[3] = str(random.randint(1, 5))
        rows.append(dup)
        rid += 1

    # rating_id 重复
    for base in (50, 55, 60):
        dup = rows[base].copy()
        dup[1] = f"U{random.randint(1, 300):04d}"
        dup[2] = f"I{random.randint(1, 500):04d}"
        rows.append(dup)

    # 孤儿引用
    for _ in range(3):
        rows.append([str(rid), "U9999", f"I{random.randint(1, 500):04d}", "4", "浏览", "2026-05-01 10:00:00"])
        rid += 1
    for _ in range(3):
        rows.append([str(rid), f"U{random.randint(1, 300):04d}", "I9999", "4", "浏览", "2026-05-01 10:00:00"])
        rid += 1

    # 日期格式不统一
    rows[70][5] = "2026/9/1 10:00"
    rows[71][5] = "2026年9月1日"
    rows[72][5] = ""
    return rows


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for filename, rows in (
        ("users.csv", build_users()),
        ("items.csv", build_items()),
        ("ratings.csv", build_ratings()),
    ):
        with (RAW_DIR / filename).open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(rows)
        print(f"已生成 {filename}：{len(rows) - 1} 行")


if __name__ == "__main__":
    main()
