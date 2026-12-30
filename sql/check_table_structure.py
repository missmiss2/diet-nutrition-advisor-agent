"""
检查 diet_nutrition 数据库各表的结构
"""
import pymysql

# 数据库连接配置
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': '123456',
    'database': 'diet_nutrition',
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor
}

def check_table_structure():
    conn = pymysql.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cursor:
            tables = ['users', 'food_nutrition', 'diet_records', 'user_preferences']
            
            for table in tables:
                print(f"\n{'='*60}")
                print(f"表: {table}")
                print('='*60)
                
                # 查看表结构
                cursor.execute(f"DESCRIBE {table}")
                columns = cursor.fetchall()
                
                print(f"{'字段名':<20} {'类型':<20} {'允许NULL':<10} {'键':<10} {'默认值':<15} {'额外':<15}")
                print('-'*90)
                
                for col in columns:
                    print(f"{col['Field']:<20} {col['Type']:<20} {col['Null']:<10} {col['Key']:<10} {str(col['Default']):<15} {col['Extra']:<15}")
                
                # 查看示例数据
                cursor.execute(f"SELECT * FROM {table} LIMIT 3")
                rows = cursor.fetchall()
                
                if rows:
                    print(f"\n示例数据 (前3条):")
                    for i, row in enumerate(rows, 1):
                        print(f"  {i}. {row}")
                else:
                    print(f"\n(表为空)")
                    
    finally:
        conn.close()

if __name__ == '__main__':
    print("检查数据库表结构...")
    check_table_structure()
    print("\n完成！")
