from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from typing import Iterator

from app.config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS foods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    aliases TEXT NOT NULL DEFAULT '[]',
    category TEXT NOT NULL,
    serving_amount REAL NOT NULL,
    serving_unit TEXT NOT NULL,
    protein_g REAL NOT NULL DEFAULT 0,
    fat_g REAL NOT NULL DEFAULT 0,
    carbs_g REAL NOT NULL DEFAULT 0,
    calories REAL NOT NULL DEFAULT 0,
    serving_basis TEXT NOT NULL DEFAULT '可食量',
    purchase_amount REAL,
    cooked_amount REAL,
    portion_description TEXT NOT NULL DEFAULT '',
    source_note TEXT NOT NULL DEFAULT '',
    verified INTEGER NOT NULL DEFAULT 1,
    source_name TEXT NOT NULL,
    source_page INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL,
    page_number INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding TEXT,
    UNIQUE(source_name, page_number, chunk_index)
);

CREATE TABLE IF NOT EXISTS meal_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    eaten_at TEXT NOT NULL,
    meal_name TEXT NOT NULL,
    raw_text TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS meal_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    meal_entry_id INTEGER NOT NULL,
    food_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    unit TEXT NOT NULL,
    servings REAL NOT NULL,
    FOREIGN KEY(meal_entry_id) REFERENCES meal_entries(id) ON DELETE CASCADE,
    FOREIGN KEY(food_id) REFERENCES foods(id)
);

CREATE TABLE IF NOT EXISTS daily_targets (
    category TEXT PRIMARY KEY,
    servings REAL NOT NULL CHECK(servings >= 0)
);

CREATE TABLE IF NOT EXISTS daily_nutrient_targets (
    nutrient TEXT PRIMARY KEY,
    amount REAL NOT NULL CHECK(amount >= 0)
);

CREATE TABLE IF NOT EXISTS food_preferences (
    food_id INTEGER PRIMARY KEY,
    is_favorite INTEGER NOT NULL DEFAULT 0 CHECK(is_favorite IN (0, 1)),
    use_count INTEGER NOT NULL DEFAULT 0 CHECK(use_count >= 0),
    last_used_at TEXT,
    FOREIGN KEY(food_id) REFERENCES foods(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS conversation_contexts (
    conversation_id TEXT PRIMARY KEY,
    last_question TEXT NOT NULL,
    last_answer TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


FOOD_SEED = [
    {
        "name": "白飯",
        "aliases": ["飯", "米飯"],
        "category": "全榖雜糧類",
        "serving_amount": 40,
        "serving_unit": "公克",
        "protein_g": 2,
        "fat_g": 0,
        "carbs_g": 15,
        "calories": 70,
        "source_page": 7,
        "serving_basis": "可食重量（熟）",
        "portion_description": "1/4 碗",
    },
    {
        "name": "地瓜",
        "aliases": ["蕃薯", "番薯"],
        "category": "全榖雜糧類",
        "serving_amount": 55,
        "serving_unit": "公克",
        "protein_g": 2,
        "fat_g": 0,
        "carbs_g": 15,
        "calories": 70,
        "source_page": 7,
        "serving_basis": "可食重量",
        "portion_description": "1/2 個（小）",
    },
    {
        "name": "吐司",
        "aliases": ["全麥吐司"],
        "category": "全榖雜糧類",
        "serving_amount": 30,
        "serving_unit": "公克",
        "protein_g": 2,
        "fat_g": 0,
        "carbs_g": 15,
        "calories": 70,
        "source_page": 7,
        "serving_basis": "可食重量",
        "portion_description": "約 1/2～1/3 片",
    },
    {
        "name": "低脂奶",
        "aliases": ["低脂牛奶", "低脂鮮奶"],
        "category": "乳品類（低脂）",
        "serving_amount": 240,
        "serving_unit": "毫升",
        "protein_g": 8,
        "fat_g": 4,
        "carbs_g": 12,
        "calories": 120,
        "source_page": 2,
        "serving_basis": "容量",
        "portion_description": "1 杯",
    },
    {
        "name": "無糖豆漿",
        "aliases": ["豆漿"],
        "category": "豆魚蛋肉類（低脂）",
        "serving_amount": 190,
        "serving_unit": "毫升",
        "protein_g": 7,
        "fat_g": 3,
        "carbs_g": 0,
        "calories": 55,
        "source_page": 4,
        "serving_basis": "容量",
    },
    {
        "name": "雞胸肉",
        "aliases": ["雞里肉", "雞胸"],
        "category": "豆魚蛋肉類（低脂）",
        "serving_amount": 30,
        "serving_unit": "公克",
        "protein_g": 7,
        "fat_g": 3,
        "carbs_g": 0,
        "calories": 55,
        "source_page": 3,
        "serving_basis": "可食部分生重",
        "cooked_amount": 30,
    },
    {
        "name": "雞蛋",
        "aliases": ["蛋"],
        "category": "豆魚蛋肉類（中脂）",
        "serving_amount": 55,
        "serving_unit": "公克",
        "protein_g": 7,
        "fat_g": 5,
        "carbs_g": 0,
        "calories": 75,
        "source_page": 5,
        "serving_basis": "可食部分生重",
        "portion_description": "約 1 顆",
    },
    {
        "name": "傳統豆腐",
        "aliases": ["板豆腐", "豆腐"],
        "category": "豆魚蛋肉類（中脂）",
        "serving_amount": 80,
        "serving_unit": "公克",
        "protein_g": 7,
        "fat_g": 5,
        "carbs_g": 0,
        "calories": 75,
        "source_page": 5,
        "serving_basis": "可食部分生重",
    },
    {
        "name": "香蕉",
        "aliases": [],
        "category": "水果類",
        "serving_amount": 70,
        "serving_unit": "公克",
        "protein_g": 0,
        "fat_g": 0,
        "carbs_g": 15,
        "calories": 60,
        "source_page": 10,
        "serving_basis": "可食量",
        "purchase_amount": 95,
        "portion_description": "大 1/2 根或小 1 根",
    },
    {
        "name": "富士蘋果",
        "aliases": ["蘋果"],
        "category": "水果類",
        "serving_amount": 130,
        "serving_unit": "公克",
        "protein_g": 0,
        "fat_g": 0,
        "carbs_g": 15,
        "calories": 60,
        "source_page": 9,
        "serving_basis": "可食量",
        "purchase_amount": 145,
        "portion_description": "小 1 個",
    },
    {
        "name": "一般蔬菜",
        "aliases": ["青菜", "蔬菜"],
        "category": "蔬菜類",
        "serving_amount": 100,
        "serving_unit": "公克",
        "protein_g": 1,
        "fat_g": 0,
        "carbs_g": 5,
        "calories": 25,
        "source_page": 8,
        "serving_basis": "可食部分",
    },
    {
        "name": "橄欖油",
        "aliases": [],
        "category": "油脂與堅果類",
        "serving_amount": 5,
        "serving_unit": "公克",
        "protein_g": 0,
        "fat_g": 5,
        "carbs_g": 0,
        "calories": 45,
        "source_page": 11,
        "serving_basis": "可食量",
        "purchase_amount": 5,
        "portion_description": "1 茶匙",
    },
]


def _catalog_food(
    name: str,
    category: str,
    amount: float,
    unit: str,
    page: int,
    protein: float,
    fat: float,
    carbs: float,
    calories: float,
    *,
    aliases: list[str] | None = None,
    basis: str = "可食量",
    purchase: float | None = None,
    cooked: float | None = None,
    portion: str = "",
    note: str = "",
) -> dict:
    return {
        "name": name,
        "aliases": aliases or [],
        "category": category,
        "serving_amount": amount,
        "serving_unit": unit,
        "protein_g": protein,
        "fat_g": fat,
        "carbs_g": carbs,
        "calories": calories,
        "source_page": page,
        "serving_basis": basis,
        "purchase_amount": purchase,
        "cooked_amount": cooked,
        "portion_description": portion,
        "source_note": note,
    }


# Frequently used, manually verified rows from the attached exchange table.
# Keeping these structured prevents an LLM from guessing columns in extracted PDF text.
FOOD_SEED.extend(
    [
        _catalog_food("全脂奶", "乳品類（全脂）", 240, "毫升", 2, 8, 8, 12, 150, aliases=["全脂牛奶"], basis="容量", portion="1 杯"),
        _catalog_food("無糖優格", "乳品類（低脂）", 210, "公克", 2, 8, 4, 12, 120, aliases=["優格（無糖）"], portion="3/4 杯"),
        _catalog_food("無糖優酪乳", "乳品類（低脂）", 240, "毫升", 2, 8, 4, 12, 120, aliases=["優酪乳（無糖）"], basis="容量", portion="1 杯"),
        _catalog_food("脫脂奶", "乳品類（脫脂）", 240, "毫升", 2, 8, 0, 12, 80, aliases=["脫脂牛奶"], basis="容量", portion="1 杯"),
        _catalog_food("一般魚類", "豆魚蛋肉類（低脂）", 35, "公克", 3, 7, 3, 0, 55, aliases=["魚肉"], basis="可食部分生重", note="脂肪為每份 3 公克以下"),
        _catalog_food("鮪魚", "豆魚蛋肉類（低脂）", 30, "公克", 3, 7, 3, 0, 55, basis="可食部分生重", note="脂肪為每份 3 公克以下"),
        _catalog_food("蝦仁", "豆魚蛋肉類（低脂）", 50, "公克", 3, 7, 3, 0, 55, basis="可食部分生重", note="脂肪為每份 3 公克以下"),
        _catalog_food("花枝", "豆魚蛋肉類（低脂）", 60, "公克", 3, 7, 3, 0, 55, basis="可食部分生重", note="脂肪為每份 3 公克以下"),
        _catalog_food("牡蠣", "豆魚蛋肉類（低脂）", 65, "公克", 3, 7, 3, 0, 55, basis="可食部分生重", cooked=35, note="脂肪為每份 3 公克以下"),
        _catalog_food("瘦豬肉", "豆魚蛋肉類（低脂）", 35, "公克", 3, 7, 3, 0, 55, aliases=["豬大里肌", "瘦豬後腿肉", "瘦豬前腿肉"], basis="可食部分生重", cooked=30, note="脂肪為每份 3 公克以下"),
        _catalog_food("牛腱", "豆魚蛋肉類（低脂）", 35, "公克", 3, 7, 3, 0, 55, basis="可食部分生重", note="脂肪為每份 3 公克以下"),
        _catalog_food("雞腿", "豆魚蛋肉類（低脂）", 40, "公克", 3, 7, 3, 0, 55, basis="可食部分生重", note="脂肪為每份 3 公克以下"),
        _catalog_food("毛豆", "豆魚蛋肉類（低脂）", 50, "公克", 4, 7, 3, 5, 55, basis="可食部分生重", note="另含約 5 公克碳水化合物"),
        _catalog_food("豆包", "豆魚蛋肉類（低脂）", 30, "公克", 4, 7, 3, 0, 55, basis="可食部分生重"),
        _catalog_food("鮭魚", "豆魚蛋肉類（中脂）", 35, "公克", 5, 7, 5, 0, 75, basis="可食部分生重", cooked=30),
        _catalog_food("鱈魚", "豆魚蛋肉類（中脂）", 50, "公克", 5, 7, 5, 0, 75, aliases=["比目魚"], basis="可食部分生重"),
        _catalog_food("豬排", "豆魚蛋肉類（中脂）", 35, "公克", 5, 7, 5, 0, 75, aliases=["豬大排", "豬小排"], basis="可食部分生重", cooked=30),
        _catalog_food("羊肉", "豆魚蛋肉類（中脂）", 35, "公克", 5, 7, 5, 0, 75, basis="可食部分生重", cooked=30),
        _catalog_food("雞翅", "豆魚蛋肉類（中脂）", 40, "公克", 5, 7, 5, 0, 75, basis="可食部分生重"),
        _catalog_food("五香豆干", "豆魚蛋肉類（中脂）", 35, "公克", 5, 7, 5, 0, 75, basis="可食部分生重"),
        _catalog_food("黃豆干", "豆魚蛋肉類（中脂）", 70, "公克", 5, 7, 5, 0, 75, basis="可食部分生重"),
        _catalog_food("嫩豆腐", "豆魚蛋肉類（中脂）", 140, "公克", 5, 7, 5, 0, 75, basis="可食部分生重", portion="約 1/2 盒"),
        _catalog_food("秋刀魚", "豆魚蛋肉類（高脂）", 35, "公克", 6, 7, 10, 0, 120, basis="可食部分生重"),
        _catalog_food("百頁豆腐", "豆魚蛋肉類（高脂）", 70, "公克", 6, 7, 10, 0, 120, basis="可食部分生重"),
        _catalog_food("糙米", "全榖雜糧類", 20, "公克", 7, 2, 0, 15, 70, aliases=["胚芽米", "什穀米"], basis="可食重量（生）", portion="1/8 米杯"),
        _catalog_food("麥片", "全榖雜糧類", 20, "公克", 7, 2, 0, 15, 70, aliases=["燕麥", "燕麥片"], basis="可食重量（乾）", portion="3 湯匙"),
        _catalog_food("熟麵條", "全榖雜糧類", 60, "公克", 7, 2, 0, 15, 70, aliases=["麵條（熟）"], basis="可食重量（熟）", portion="1/2 碗"),
        _catalog_food("油麵", "全榖雜糧類", 45, "公克", 7, 2, 0, 15, 70, basis="可食重量", portion="1/2 碗"),
        _catalog_food("義大利麵", "全榖雜糧類", 20, "公克", 7, 2, 0, 15, 70, aliases=["義大利麵（乾）"], basis="可食重量（乾）"),
        _catalog_food("饅頭", "全榖雜糧類", 30, "公克", 7, 2, 0, 15, 70, basis="可食重量", portion="1/3 個（中）"),
        _catalog_food("蘿蔔糕", "全榖雜糧類", 50, "公克", 7, 2, 0, 15, 70, basis="可食重量", portion="1 塊（6×8×1.5 公分）"),
        _catalog_food("馬鈴薯", "全榖雜糧類", 90, "公克", 7, 2, 0, 15, 70, basis="可食重量", portion="1/2 個（中）"),
        _catalog_food("山藥", "全榖雜糧類", 80, "公克", 7, 2, 0, 15, 70, basis="可食重量", portion="1 塊"),
        _catalog_food("芋頭", "全榖雜糧類", 55, "公克", 7, 2, 0, 15, 70, basis="可食重量", portion="滾刀塊 3～4 塊"),
        _catalog_food("玉米", "全榖雜糧類", 85, "公克", 7, 2, 0, 15, 70, aliases=["玉米粒"], basis="可食重量", portion="約 2/3 根"),
        _catalog_food("南瓜", "全榖雜糧類", 85, "公克", 7, 2, 0, 15, 70, basis="可食重量"),
        _catalog_food("柳丁", "水果類", 130, "公克", 9, 0, 0, 15, 60, basis="可食量", purchase=170, portion="1 個"),
        _catalog_food("芭樂", "水果類", 155, "公克", 9, 0, 0, 15, 60, aliases=["葫蘆芭樂", "土芭樂"], basis="可食量", portion="1 個"),
        _catalog_food("紅西瓜", "水果類", 180, "公克", 9, 0, 0, 15, 60, aliases=["西瓜"], basis="可食量", purchase=320, portion="1 片"),
        _catalog_food("葡萄", "水果類", 85, "公克", 10, 0, 0, 15, 60, basis="可食量", purchase=105, portion="13 個"),
        _catalog_food("奇異果", "水果類", 105, "公克", 10, 0, 0, 15, 60, basis="可食量", purchase=125, portion="1 1/2 個"),
        _catalog_food("鳳梨", "水果類", 110, "公克", 10, 0, 0, 15, 60, basis="可食量", purchase=205, portion="約 1/10 片"),
        _catalog_food("草莓", "水果類", 160, "公克", 10, 0, 0, 15, 60, basis="可食量", purchase=170, portion="小顆約 16 個"),
        _catalog_food("火龍果", "水果類", 110, "公克", 10, 0, 0, 15, 60, basis="可食量"),
        _catalog_food("高麗菜", "蔬菜類", 100, "公克", 8, 1, 0, 5, 25, aliases=["甘藍"], basis="可食部分"),
        _catalog_food("花椰菜", "蔬菜類", 100, "公克", 8, 1, 0, 5, 25, basis="可食部分"),
        _catalog_food("菠菜", "蔬菜類", 100, "公克", 8, 1, 0, 5, 25, basis="可食部分"),
        _catalog_food("番茄", "蔬菜類", 100, "公克", 8, 1, 0, 5, 25, aliases=["大番茄"], basis="可食部分"),
        _catalog_food("小黃瓜", "蔬菜類", 100, "公克", 8, 1, 0, 5, 25, basis="可食部分"),
        _catalog_food("胡蘿蔔", "蔬菜類", 100, "公克", 8, 1, 0, 5, 25, basis="可食部分"),
        _catalog_food("香菇", "蔬菜類", 100, "公克", 8, 1, 0, 5, 25, basis="可食部分"),
        _catalog_food("麻油", "油脂與堅果類", 5, "公克", 11, 0, 5, 0, 45, aliases=["芝麻油"], portion="1 茶匙"),
        _catalog_food("奶油", "油脂與堅果類", 6, "公克", 11, 0, 5, 0, 45, portion="1 茶匙"),
        _catalog_food("花生仁", "油脂與堅果類", 13, "公克", 12, 4, 5, 0, 45, aliases=["花生"], portion="約 10 粒", note="另含約 4 公克蛋白質"),
        _catalog_food("杏仁果", "油脂與堅果類", 7, "公克", 12, 2, 5, 0, 45, portion="約 5 粒", note="另含約 2 公克蛋白質"),
        _catalog_food("腰果", "油脂與堅果類", 10, "公克", 12, 2, 5, 0, 45, portion="約 5 粒", note="另含約 2 公克蛋白質"),
        _catalog_food("核桃仁", "油脂與堅果類", 7, "公克", 12, 1, 5, 0, 45, aliases=["核桃"], portion="約 2 粒", note="另含約 1 公克蛋白質"),
    ]
)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database() -> None:
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    with connect() as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = NORMAL")
        connection.executescript(SCHEMA)
        chunk_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(document_chunks)").fetchall()
        }
        if "embedding" not in chunk_columns:
            connection.execute("ALTER TABLE document_chunks ADD COLUMN embedding TEXT")
        food_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(foods)").fetchall()
        }
        food_migrations = {
            "serving_basis": "TEXT NOT NULL DEFAULT '可食量'",
            "purchase_amount": "REAL",
            "cooked_amount": "REAL",
            "portion_description": "TEXT NOT NULL DEFAULT ''",
            "source_note": "TEXT NOT NULL DEFAULT ''",
            "verified": "INTEGER NOT NULL DEFAULT 1",
        }
        for column, definition in food_migrations.items():
            if column not in food_columns:
                connection.execute(f"ALTER TABLE foods ADD COLUMN {column} {definition}")
        for food in FOOD_SEED:
            connection.execute(
                """
                INSERT INTO foods (
                    name, aliases, category, serving_amount, serving_unit,
                    protein_g, fat_g, carbs_g, calories, serving_basis,
                    purchase_amount, cooked_amount, portion_description,
                    source_note, verified, source_name, source_page
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    aliases=excluded.aliases,
                    category=excluded.category,
                    serving_amount=excluded.serving_amount,
                    serving_unit=excluded.serving_unit,
                    protein_g=excluded.protein_g,
                    fat_g=excluded.fat_g,
                    carbs_g=excluded.carbs_g,
                    calories=excluded.calories,
                    serving_basis=excluded.serving_basis,
                    purchase_amount=excluded.purchase_amount,
                    cooked_amount=excluded.cooked_amount,
                    portion_description=excluded.portion_description,
                    source_note=excluded.source_note,
                    verified=excluded.verified,
                    source_name=excluded.source_name,
                    source_page=excluded.source_page
                """,
                (
                    food["name"],
                    json.dumps(food["aliases"], ensure_ascii=False),
                    food["category"],
                    food["serving_amount"],
                    food["serving_unit"],
                    food["protein_g"],
                    food["fat_g"],
                    food["carbs_g"],
                    food["calories"],
                    food.get("serving_basis", "可食量"),
                    food.get("purchase_amount"),
                    food.get("cooked_amount"),
                    food.get("portion_description", ""),
                    food.get("source_note", ""),
                    1,
                    "食物代換表.pdf",
                    food["source_page"],
                ),
            )
        # Existing meal history predates personalized recommendations. Seed each
        # food only once so old records influence ranking without double counting
        # on later application starts.
        connection.execute(
            """
            INSERT INTO food_preferences (food_id, use_count, last_used_at)
            SELECT mi.food_id, COUNT(*), MAX(me.created_at)
            FROM meal_items mi
            JOIN meal_entries me ON me.id = mi.meal_entry_id
            GROUP BY mi.food_id
            ON CONFLICT(food_id) DO NOTHING
            """
        )

