"""
批量导入常见食物营养数据
用法：python sql/batch_insert_foods.py
"""
import os
import sys
import pymysql
from dotenv import load_dotenv

load_dotenv()

def get_db_connection():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "diet_nutrition"),
        charset='utf8mb4',
    )

def main():
    sql_path = os.path.join(os.path.dirname(__file__), 'batch_insert_foods.sql')
    
    print(f"读取SQL文件：{sql_path}")
    
    with open(sql_path, 'r', encoding='utf-8') as f:
        sql_content = f.read()
    
    # 按分号分割语句
    statements = [s.strip() for s in sql_content.split(';') if s.strip() and not s.strip().startswith('--')]
    
    print(f"共 {len(statements)} 条SQL语句")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        for i, stmt in enumerate(statements):
            cursor.execute(stmt)
            print(f"[{i+1}/{len(statements)}] 执行成功")
        
        conn.commit()
        print("\n全部导入完成！")
        
        # 查询总数
        cursor.execute("SELECT COUNT(*) FROM food_nutrition")
        count = cursor.fetchone()[0]
        print(f"food_nutrition表共有 {count} 条食物数据")
        
    except Exception as e:
        conn.rollback()
        print(f"导入失败：{e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    main()
