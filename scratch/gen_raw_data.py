"""生成课堂练习用的模拟原始数据（一次性脚本，不进主线）。

产物：data/raw/users.csv、items.csv、ratings.csv
刻意注入缺失、重复、越界、写法不统一、孤儿引用等脏数据，供功能 1-3 使用。

运行：uv run python scratch/gen_raw_data.py
"""

from __future__ import annotations

import csv
import random
from datetime import datetime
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

# 真实校园二手物品名称库（按品类），每项为 (物品名, 典型二手价/元)，让模拟数据更贴近现实
ITEM_CATALOG: dict[str, list[tuple[str, float]]] = {
    "图书": [
        ("高等数学（第七版）同济大学", 15), ("线性代数（第六版）同济", 12), ("概率论与数理统计 浙大第四版", 14),
        ("大学物理（第七版）", 16), ("C程序设计（第五版）谭浩强", 18), ("数据结构（C语言版）严蔚敏", 20),
        ("计算机网络（第七版）谢希仁", 22), ("操作系统（第四版）汤小丹", 20), ("数据库系统概论（第五版）王珊", 22),
        ("软件工程导论（第六版）", 18), ("编译原理（第三版）", 16), ("计算机组成原理（第二版）唐朔飞", 18),
        ("Python编程：从入门到实践", 35), ("Java核心技术 卷I", 45), ("算法导论（原书第三版）", 50),
        ("考研英语词汇 红宝书", 25), ("考研政治 肖秀荣1000题", 28), ("考研数学复习全书 李永乐", 30),
        ("英语四级真题 华研外语", 18), ("英语六级真题 星火", 18), ("微观经济学（第八版）曼昆", 35),
        ("管理学（第13版）罗宾斯", 30), ("市场营销原理（第17版）", 28), ("会计学原理", 25),
        ("现代汉语（增订六版）", 22), ("中国近现代史纲要", 12), ("马克思主义基本原理", 12),
    ],
    "数码": [
        ("iPad Air 4 64G", 2200), ("iPad Air 5 256G", 3200), ("iPad 2021 第9代", 1500), ("iPhone 12 128G", 1800),
        ("iPhone 13 256G", 2800), ("iPhone 11 64G", 1300), ("MacBook Air M1", 4200), ("MacBook Pro 13 2020", 4500),
        ("ThinkPad X1 Carbon", 3800), ("华为 MatePad 11", 1600), ("华为 MateBook 14", 3200), ("小米平板5 Pro", 1500),
        ("小米笔记本 Pro 14", 3000), ("联想小新 Pro 16", 3500), ("荣耀 MagicBook 14", 3000), ("AirPods Pro 2", 900),
        ("AirPods 3", 500), ("索尼 WH-1000XM4", 1100), ("漫步者 W820NB", 200), ("罗技 MX Master 3", 350),
        ("罗技 G304 无线鼠标", 120), ("机械键盘 樱桃红轴", 300), ("京造 K2 蓝牙键盘", 180), ("27寸 2K 显示器", 700),
        ("24寸 1080P 显示器", 350), ("移动硬盘 1T 西数", 220), ("U盘 128G 闪迪", 45), ("充电宝 20000mAh 倍思", 90),
        ("充电器 65W 氮化镓", 60), ("小米手环7", 100), ("Kindle Paperwhite 5", 450), ("三星 980 SSD 500G", 220),
    ],
    "服饰": [
        ("优衣库 摇粒绒外套", 90), ("优衣库 基础款T恤", 25), ("无印良品 法兰绒衬衫", 80), ("耐克 卫衣", 160),
        ("阿迪达斯 运动裤", 130), ("李宁 训练外套", 150), ("ZARA 牛仔外套", 120), ("北面 冲锋衣", 280),
        ("波司登 轻薄羽绒服", 200), ("匡威 帆布鞋", 150), ("Vans 板鞋", 180), ("耐克 Air Force 1", 280),
        ("回力 帆布鞋", 45), ("安踏 跑步鞋", 160), ("安踏 运动套装", 120), ("蕉下 防晒衣", 90),
        ("保暖内衣 猫人", 40), ("加绒卫裤", 50), ("圆领针织衫毛衣", 60), ("棒球外套", 100),
        ("连帽卫衣 宽松款", 70), ("直筒牛仔裤", 60), ("运动三分短裤", 25), ("短款棉服", 130),
    ],
    "运动": [
        ("篮球 斯伯丁 7号", 80), ("篮球 威尔胜", 90), ("羽毛球拍 尤尼克斯", 280), ("羽毛球拍 李宁", 200),
        ("乒乓球拍 红双喜", 120), ("足球 世达", 90), ("瑜伽垫 加厚15mm", 30), ("哑铃 可调 20kg", 180),
        ("哑铃 10kg 一对", 80), ("负重跳绳", 25), ("拉力器 扩胸", 30), ("仰卧起坐辅助器", 50),
        ("健身手套", 25), ("运动护膝", 35), ("运动护腕", 20), ("篮球护具套装", 45),
        ("羽毛球 尼龙球", 30), ("乒乓球 三星", 25), ("网球拍 威尔逊", 260), ("游泳装备套装", 60),
        ("滑板 双翘", 120), ("平衡车", 280), ("飞盘", 25), ("登山杖", 40),
    ],
    "生活": [
        ("台灯 护眼 LED", 70), ("小风扇 桌面 静音", 35), ("收纳箱 66L", 25), ("衣架 20个装", 15),
        ("床上小桌子", 35), ("电热毯 单人", 50), ("电热水壶 1.5L", 50), ("保温杯 膳魔师", 90),
        ("雨伞 全自动", 30), ("室内拖鞋", 15), ("全身镜", 60), ("粘毛器", 15),
        ("拖把", 25), ("垃圾桶", 15), ("床帘 遮光", 40), ("蚊帐 学生宿舍", 25),
        ("记忆棉枕头", 45), ("春秋被", 60), ("床单三件套", 50), ("记忆棉坐垫", 35),
        ("靠枕", 25), ("插排 公牛 6位", 35), ("电子闹钟", 25), ("晾衣架", 30),
    ],
    "美妆": [
        ("面膜 补水 10片", 35), ("洗面奶 温和", 30), ("水乳套装", 80), ("精华液", 60),
        ("防晒霜 SPF50", 50), ("口红 哑光", 45), ("眼影盘", 55), ("粉底液", 65),
        ("眉笔", 15), ("睫毛膏", 40), ("卸妆水", 25), ("化妆棉", 12),
        ("美妆蛋", 10), ("卷发棒", 50), ("直发夹板", 45), ("吹风机 负离子", 70),
        ("香水 小样", 40), ("护手霜", 15), ("身体乳", 25), ("洁面仪", 80),
        ("修容", 30), ("定妆散粉", 35), ("化妆刷套装", 40), ("唇釉", 30),
    ],
    "文具": [
        ("中性笔 0.5mm 黑色 10支", 15), ("笔记本 A5 网格", 10), ("笔记本 B5 横线", 12), ("自动铅笔 0.7mm", 12),
        ("荧光笔 6色套装", 18), ("便利贴", 8), ("书签", 5), ("文件袋 A4", 6),
        ("多层文件夹", 15), ("订书机", 18), ("回形针 盒装", 6), ("双面胶", 5),
        ("胶带切割器", 15), ("剪刀", 8), ("美工刀", 8), ("计算器 科学函数", 30),
        ("圆规套装", 12), ("尺子套装", 6), ("橡皮", 3), ("钢笔 英雄", 30),
        ("毛笔 狼毫", 15), ("水彩笔 24色", 20), ("马克笔 30色", 35), ("素描本", 12),
    ],
    "电器": [
        ("电饭煲 3L", 120), ("电磁炉 家用", 100), ("微波炉", 220), ("电煮锅 小功率", 50),
        ("空气炸锅", 180), ("电压力锅", 150), ("榨汁机", 60), ("小冰箱 单门", 350),
        ("迷你洗衣机", 280), ("吹风机 大功率", 50), ("电动牙刷", 90), ("剃须刀 飞利浦", 120),
        ("挂烫机", 80), ("加湿器", 50), ("电暖器", 90), ("智能台灯", 110),
        ("落地电风扇", 100), ("暖手宝", 30), ("电饼铛", 70), ("煮蛋器", 35),
        ("破壁机", 220), ("扫地机器人", 500), ("电烤箱", 160), ("电饭煲 1.6L", 80),
    ],
}

# 各品类相关标签池（让标签与物品更匹配）
CATEGORY_TAGS: dict[str, list[str]] = {
    "图书": ["考研", "四六级", "九成新", "有笔记", "无笔记", "包邮", "急出", "毕业清仓", "可小刀", "学长自用", "编程", "宿舍必备"],
    "数码": ["九成新", "配件齐全", "可小刀", "急出", "包邮", "学长自用", "毕业清仓", "编程", "宿舍必备", "几乎全新"],
    "服饰": ["九成新", "包邮", "可小刀", "急出", "毕业清仓", "学长自用", "几乎全新", "宿舍必备"],
    "运动": ["九成新", "包邮", "可小刀", "急出", "毕业清仓", "运动", "学长自用", "宿舍必备"],
    "生活": ["九成新", "包邮", "可小刀", "急出", "毕业清仓", "宿舍必备", "学长自用", "几乎全新"],
    "美妆": ["九成新", "包邮", "可小刀", "急出", "毕业清仓", "几乎全新", "未拆封", "学长自用"],
    "文具": ["九成新", "包邮", "可小刀", "急出", "毕业清仓", "考研", "四六级", "编程", "学长自用", "宿舍必备"],
    "电器": ["九成新", "包邮", "可小刀", "急出", "毕业清仓", "宿舍必备", "学长自用", "配件齐全", "几乎全新"],
}

CONDITION_SUFFIXES = ["九成新", "八成新", "几乎全新", "自用一手", "带原包装", "配件齐全", "毕业清仓", "急出", "轻微使用痕迹", "无划痕"]
BOOK_SUFFIXES = ["有少量笔记", "无笔记无划线", "配套习题册", "考研自用", "附赠资料"]

BEHAVIORS = ["浏览", "浏览", "浏览", "收藏", "收藏", "成交"]


def shift_months(moment: datetime, months: int) -> datetime:
    """把日期往前推若干个月（按自然月计算，日取 28 以内避免月末越界）。"""
    year = moment.year + (moment.month - 1 - months) // 12
    month = (moment.month - 1 - months) % 12 + 1
    return moment.replace(year=year, month=month, day=min(moment.day, 28))


def ownership_fields(item_no: int, published: str, tags: str) -> tuple[str, str]:
    """由 item_id 确定性生成「购买时间 + 已使用月数」，不消耗随机序列。

    这样新增字段不会改变已有标题 / 价格 / 标签 / 日期的取值，
    购买时间 = 上架时间往前推「已使用月数 + 闲置月数」，保证 购买时间 < 上架时间。
    """
    published_dt = datetime.strptime(published, "%Y-%m-%d %H:%M:%S")
    used = (item_no * 7) % 25
    if "未拆封" in tags:
        used = 0
    idle = item_no % 3  # 到手后闲置几个月才挂出来
    bought = shift_months(published_dt, used + idle)
    return bought.strftime("%Y-%m-%d"), str(used)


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
    rows = [
        [
            "item_id", "title", "category", "price_orig",
            "tags", "published_at", "bought_at", "used_months",
        ]
    ]
    for i in range(1, 521):
        iid = f"I{i:04d}"
        category = random.choice(CATEGORIES)
        base, point = random.choice(ITEM_CATALOG[category])
        suffix_pool = BOOK_SUFFIXES if category == "图书" else CONDITION_SUFFIXES
        suffix = random.choice(suffix_pool) if random.random() < 0.6 else ""
        title = f"{base} {suffix}".strip()
        # 在典型二手价基础上浮动 0.7~1.15 倍，模拟不同成色与议价空间
        price = f"{max(point * random.uniform(0.7, 1.15), 1.0):.2f}"
        tag_pool = CATEGORY_TAGS[category]
        tags = "；".join(random.sample(tag_pool, random.randint(1, min(4, len(tag_pool)))))
        date = f"2026-{random.randint(1, 9):02d}-{random.randint(1, 28):02d} 12:00:00"
        bought_at, used_months = ownership_fields(i, date, tags)
        rows.append(
            [iid, title, category, price, tags, date, bought_at, used_months]
        )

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
