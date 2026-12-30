"""Upgrade an initialized MySQL schema and add public USDA food records."""

import csv
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils.db import get_db_connection


def columns(cursor, table):
    cursor.execute(f"SHOW COLUMNS FROM {table}")
    return {row["Field"]: row["Type"] for row in cursor.fetchall()}


def upgrade(cursor):
    user_columns = columns(cursor, "users")
    if "password" not in user_columns:
        cursor.execute("ALTER TABLE users ADD COLUMN password VARCHAR(100) DEFAULT NULL")
    if "source_url" not in columns(cursor, "food_nutrition"):
        cursor.execute("ALTER TABLE food_nutrition ADD COLUMN source_url VARCHAR(255) DEFAULT NULL")
    meal_columns = columns(cursor, "diet_records")
    if meal_columns["calories"].lower() != "decimal(7,2)":
        cursor.execute("ALTER TABLE diet_records MODIFY calories DECIMAL(7,2) DEFAULT 0")
    if "ingredients" not in meal_columns:
        cursor.execute("ALTER TABLE diet_records ADD COLUMN ingredients JSON DEFAULT NULL")
    if "revision" not in meal_columns:
        cursor.execute("ALTER TABLE diet_records ADD COLUMN revision BIGINT UNSIGNED NOT NULL DEFAULT 0")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
            user_id VARCHAR(20) NOT NULL,
            role ENUM('user', 'assistant') NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            conversation_id VARCHAR(64) DEFAULT NULL,
            KEY idx_user_time (user_id, created_at),
            KEY idx_conv (user_id, conversation_id, id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    if "conversation_id" not in columns(cursor, "chat_history"):
        cursor.execute("""ALTER TABLE chat_history ADD COLUMN conversation_id VARCHAR(64) DEFAULT NULL,
                          ADD KEY idx_conv (user_id, conversation_id, id)""")


def seed_usda(cursor):
    seed_path = Path(__file__).with_name("usda_foods.csv")
    with seed_path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))

    cursor.execute("SELECT food_name FROM food_nutrition")
    existing = {row["food_name"] for row in cursor.fetchall()}
    new_rows = [row for row in rows if row["food_name"] not in existing]
    fields = ("calories_per_100g", "protein_g", "fat_g", "carb_g", "fiber_g")
    if new_rows:
        cursor.executemany("""
            INSERT INTO food_nutrition (food_name, category, calories_per_100g,
                protein_g, fat_g, carb_g, fiber_g, source_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE food_name = food_nutrition.food_name
        """, [(row["food_name"], row["category"], *(Decimal(row[field]) for field in fields),
               f"https://fdc.nal.usda.gov/food-details/{row['fdc_id']}/nutrients") for row in new_rows])
    cursor.execute("SELECT COUNT(*) AS count FROM food_nutrition")
    return len(existing), cursor.fetchone()["count"]


def main():
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT GET_LOCK(CONCAT('diet_upgrade:', DATABASE()), 10) AS acquired")
            if cursor.fetchone()["acquired"] != 1:
                raise SystemExit("数据库正在升级，请在当前升级完成后重试。")
            try:
                upgrade(cursor)
                before, after = seed_usda(cursor)
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            finally:
                cursor.execute("SELECT RELEASE_LOCK(CONCAT('diet_upgrade:', DATABASE()))")
    print(f"食物库 {before} → {after} 条，本次新增 {after - before} 条。")


if __name__ == "__main__":
    main()
