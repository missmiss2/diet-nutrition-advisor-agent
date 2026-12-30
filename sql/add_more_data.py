"""
向 diet_nutrition 数据库添加更多示例数据（根据实际表结构）
"""
import pymysql
import datetime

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

def get_connection():
    return pymysql.connect(**DB_CONFIG)

def add_users():
    """添加更多用户"""
    users = [
        ('1006', '张三', 28, '男', 172.0, 68.0, '中等', datetime.datetime.now()),
        ('1007', '李四', 35, '女', 160.0, 52.0, '轻度', datetime.datetime.now()),
        ('1008', '王五', 42, '男', 178.0, 80.0, '高度', datetime.datetime.now()),
        ('1009', '赵六', 24, '女', 165.0, 58.0, '中等', datetime.datetime.now()),
        ('1010', '钱七', 31, '男', 175.0, 72.0, '重度', datetime.datetime.now()),
    ]
    
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            sql = """INSERT IGNORE INTO users 
                     (user_id, nickname, age, gender, height, weight, activity_level, created_at) 
                     VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"""
            cursor.executemany(sql, users)
        conn.commit()
        print(f"[成功] 添加了 {len(users)} 个新用户")
    except Exception as e:
        print(f"[失败] 添加用户失败: {e}")
    finally:
        conn.close()

def add_food_nutrition():
    """添加更多食物营养数据"""
    foods = [
        ('牛肉', 250.00, 26.00, 15.00, 0.00, 0.00, '肉类'),
        ('三文鱼', 208.00, 20.00, 13.00, 0.00, 0.00, '海鲜'),
        ('鸡蛋', 155.00, 13.00, 11.00, 1.00, 0.00, '蛋奶'),
        ('豆腐', 76.00, 8.00, 4.00, 2.00, 0.50, '豆制品'),
        ('米饭', 130.00, 2.70, 0.30, 28.00, 0.40, '主食'),
        ('香蕉', 89.00, 1.10, 0.30, 23.00, 2.60, '水果'),
        ('苹果', 52.00, 0.30, 0.20, 14.00, 2.40, '水果'),
        ('牛奶', 61.00, 3.20, 3.30, 5.00, 0.00, '蛋奶'),
        ('酸奶', 72.00, 3.10, 2.70, 9.30, 0.00, '蛋奶'),
        ('燕麦', 389.00, 15.00, 7.00, 66.00, 10.00, '谷物'),
        ('西兰花', 34.00, 4.10, 0.60, 7.00, 3.30, '蔬菜'),
        ('胡萝卜', 41.00, 0.90, 0.20, 10.00, 2.80, '蔬菜'),
        ('虾仁', 99.00, 20.00, 1.00, 1.00, 0.00, '海鲜'),
        ('全麦面包', 250.00, 10.00, 3.50, 44.00, 7.00, '主食'),
        ('牛油果', 160.00, 2.00, 15.00, 9.00, 7.00, '水果'),
    ]
    
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            sql = """INSERT IGNORE INTO food_nutrition 
                     (food_name, calories_per_100g, protein_g, fat_g, carb_g, fiber_g, category) 
                     VALUES (%s, %s, %s, %s, %s, %s, %s)"""
            cursor.executemany(sql, foods)
        conn.commit()
        print(f"[成功] 添加了 {len(foods)} 种新食物营养数据")
    except Exception as e:
        print(f"[失败] 添加食物营养数据失败: {e}")
    finally:
        conn.close()

def add_diet_records():
    """添加更多饮食记录"""
    records = [
        # 用户1006
        ('1006', '2026-05-01', '早餐', '牛奶+燕麦', 250.00, 280, '', datetime.datetime.now()),
        ('1006', '2026-05-01', '午餐', '牛肉+米饭', 350.00, 620, '', datetime.datetime.now()),
        ('1006', '2026-05-01', '晚餐', '西兰花+豆腐', 300.00, 210, '', datetime.datetime.now()),
        ('1006', '2026-05-02', '早餐', '鸡蛋+全麦面包', 200.00, 320, '', datetime.datetime.now()),
        ('1006', '2026-05-02', '午餐', '三文鱼+胡萝卜', 300.00, 450, '', datetime.datetime.now()),
        # 用户1007
        ('1007', '2026-05-01', '早餐', '酸奶+苹果', 200.00, 180, '', datetime.datetime.now()),
        ('1007', '2026-05-01', '午餐', '鸡胸肉+米饭', 280.00, 380, '', datetime.datetime.now()),
        ('1007', '2026-05-01', '晚餐', '虾仁+西兰花', 250.00, 220, '', datetime.datetime.now()),
        ('1007', '2026-05-02', '早餐', '牛奶+香蕉', 220.00, 210, '', datetime.datetime.now()),
        ('1007', '2026-05-02', '午餐', '牛肉+全麦面包', 320.00, 520, '', datetime.datetime.now()),
        # 用户1008
        ('1008', '2026-05-01', '早餐', '燕麦+牛奶', 300.00, 350, '', datetime.datetime.now()),
        ('1008', '2026-05-01', '午餐', '猪肉+米饭', 400.00, 680, '', datetime.datetime.now()),
        ('1008', '2026-05-01', '晚餐', '豆腐+胡萝卜', 350.00, 280, '', datetime.datetime.now()),
    ]
    
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            sql = """INSERT IGNORE INTO diet_records 
                     (user_id, record_date, meal_type, food_name, amount, calories, notes, created_at) 
                     VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"""
            cursor.executemany(sql, records)
        conn.commit()
        print(f"[成功] 添加了 {len(records)} 条新饮食记录")
    except Exception as e:
        print(f"[失败] 添加饮食记录失败: {e}")
    finally:
        conn.close()

def add_user_preferences():
    """添加更多用户偏好数据"""
    preferences = [
        ('1006', '清淡', None, None, '海鲜', '增肌', datetime.datetime.now()),
        ('1007', '浓郁', '素食', '坚果', '甜食', '减脂', datetime.datetime.now()),
        ('1008', '酸甜', None, None, None, '控糖', datetime.datetime.now()),
        ('1009', '麻辣', None, '乳糖', '辛辣', '增重', datetime.datetime.now()),
        ('1010', '清淡', '低碳', None, '主食', '维持体重', datetime.datetime.now()),
    ]
    
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            sql = """INSERT IGNORE INTO user_preferences 
                     (user_id, taste_preference, dietary_type, allergies, dislikes, health_goal, updated_at) 
                     VALUES (%s, %s, %s, %s, %s, %s, %s)"""
            cursor.executemany(sql, preferences)
        conn.commit()
        print(f"[成功] 添加了 {len(preferences)} 条新用户偏好数据")
    except Exception as e:
        print(f"[失败] 添加用户偏好失败: {e}")
    finally:
        conn.close()

def check_data_counts():
    """检查各表数据量"""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            tables = ['users', 'food_nutrition', 'diet_records', 'user_preferences']
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) as cnt FROM {table}")
                result = cursor.fetchone()
                print(f"   {table} 表：{result['cnt']} 条记录")
    finally:
        conn.close()

if __name__ == '__main__':
    print("=" * 50)
    print("开始向数据库添加更多示例数据...")
    print("=" * 50)
    
    print("\n1. 添加用户数据...")
    add_users()
    
    print("\n2. 添加食物营养数据...")
    add_food_nutrition()
    
    print("\n3. 添加饮食记录...")
    add_diet_records()
    
    print("\n4. 添加用户偏好...")
    add_user_preferences()
    
    print("\n" + "=" * 50)
    print("数据添加完成！当前数据库状态：")
    print("=" * 50)
    check_data_counts()
