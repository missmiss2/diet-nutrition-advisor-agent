"""
把 sql/batch_insert_foods.sql 里的食物数据幂等导入数据库。
- 不做 TRUNCATE，不删除已有数据
- 用 INSERT ... ON DUPLICATE KEY UPDATE，可重复执行
- 依赖 food_name 唯一索引
用法：python sql/apply_seed_foods.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pymysql
from dotenv import load_dotenv

load_dotenv()

SQL_FILES = sorted(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), f)
    for f in os.listdir(os.path.dirname(os.path.abspath(__file__)))
    if f.startswith("batch_insert_foods") and f.endswith(".sql")
)

# 形如 ('米饭', 116.00, 2.60, 0.30, 25.90, 0.40, '主食')
ROW_RE = re.compile(
    r"\(\s*'([^']+)'\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*'([^']+)'\s*\)"
)


def parse_rows(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    rows = []
    for m in ROW_RE.finditer(text):
        name, kcal, protein, fat, carb, fiber, category = m.groups()
        rows.append((name, float(kcal), float(protein), float(fat), float(carb), float(fiber), category))
    return rows


def main():
    rows = []
    for path in SQL_FILES:
        parsed = parse_rows(path)
        print(f"{os.path.basename(path)}: 解析 {len(parsed)} 条")
        rows.extend(parsed)
    if not rows:
        print("没有解析到数据，检查 SQL 文件格式")
        return
    print(f"合计 {len(rows)} 条食物数据")

    conn = pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "diet_nutrition"),
        charset="utf8mb4",
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM food_nutrition")
            before = cur.fetchone()[0]
            inserted = 0
            for r in rows:
                cur.execute("""
                    INSERT INTO food_nutrition
                        (food_name, calories_per_100g, protein_g, fat_g, carb_g, fiber_g, category)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        calories_per_100g = VALUES(calories_per_100g),
                        protein_g = VALUES(protein_g),
                        fat_g = VALUES(fat_g),
                        carb_g = VALUES(carb_g),
                        fiber_g = VALUES(fiber_g),
                        category = VALUES(category)
                """, r)
                inserted += cur.rowcount
            conn.commit()

            cur.execute("SELECT COUNT(*) FROM food_nutrition")
            after = cur.fetchone()[0]
            cur.execute("SELECT category, COUNT(*) FROM food_nutrition GROUP BY category ORDER BY COUNT(*) DESC")
            stats = cur.fetchall()
        print(f"导入前 {before} 条 → 导入后 {after} 条（影响行数 {inserted}）")
        print("分类分布：")
        for cat, n in stats:
            print(f"  {cat or '未分类'}: {n}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
