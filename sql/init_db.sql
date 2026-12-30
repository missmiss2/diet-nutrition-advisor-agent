-- 饮食营养顾问系统 - 数据库初始化脚本
-- 数据库: diet_nutrition
-- 字符集: utf8mb4 (支持中文和emoji)

CREATE DATABASE IF NOT EXISTS diet_nutrition DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE diet_nutrition;

-- 1. 用户表
CREATE TABLE IF NOT EXISTS users (
    user_id VARCHAR(20) PRIMARY KEY COMMENT '用户ID',
    nickname VARCHAR(50) DEFAULT NULL COMMENT '昵称',
    age INT DEFAULT NULL COMMENT '年龄',
    gender ENUM('男', '女', '其他') DEFAULT NULL COMMENT '性别',
    height DECIMAL(5,1) DEFAULT NULL COMMENT '身高(cm)',
    weight DECIMAL(5,1) DEFAULT NULL COMMENT '体重(kg)',
    activity_level ENUM('久坐', '轻度', '中度', '重度', '极重') DEFAULT '轻度' COMMENT '活动水平',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '注册时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户信息表';

-- 2. 食物营养成分表
CREATE TABLE IF NOT EXISTS food_nutrition (
    id INT AUTO_INCREMENT PRIMARY KEY,
    food_name VARCHAR(50) NOT NULL UNIQUE COMMENT '食物名称',
    calories_per_100g DECIMAL(7,2) NOT NULL COMMENT '每100g热量(kcal)',
    protein_g DECIMAL(6,2) DEFAULT 0 COMMENT '蛋白质(g/100g)',
    fat_g DECIMAL(6,2) DEFAULT 0 COMMENT '脂肪(g/100g)',
    carb_g DECIMAL(6,2) DEFAULT 0 COMMENT '碳水化合物(g/100g)',
    fiber_g DECIMAL(6,2) DEFAULT 0 COMMENT '膳食纤维(g/100g)',
    category VARCHAR(30) DEFAULT NULL COMMENT '分类(主食/肉类/蔬菜/水果/饮品/零食/其他)'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='食物营养成分表';

-- 3. 用户饮食记录表
CREATE TABLE IF NOT EXISTS diet_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(20) NOT NULL COMMENT '用户ID',
    record_date DATE NOT NULL COMMENT '记录日期',
    meal_type ENUM('早餐', '午餐', '晚餐', '零食') NOT NULL COMMENT '餐次',
    food_name VARCHAR(100) NOT NULL COMMENT '食物名称',
    amount DECIMAL(6,2) DEFAULT 100 COMMENT '食用量(g或ml)',
    calories INT DEFAULT 0 COMMENT '热量(kcal)',
    notes TEXT DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uk_user_date_meal (user_id, record_date, meal_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户饮食记录表';

-- 4. 用户饮食偏好与禁忌表
CREATE TABLE IF NOT EXISTS user_preferences (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(20) NOT NULL UNIQUE COMMENT '用户ID',
    taste_preference VARCHAR(100) DEFAULT '均衡' COMMENT '口味偏好(清淡/辣/甜/均衡等)',
    dietary_type VARCHAR(50) DEFAULT NULL COMMENT '饮食类型(素食主义/蛋奶素/无肉等)',
    allergies TEXT DEFAULT NULL COMMENT '过敏原(逗号分隔,如: 海鲜,花生,牛奶)',
    dislikes TEXT DEFAULT NULL COMMENT '忌口食物(逗号分隔)',
    health_goal VARCHAR(100) DEFAULT NULL COMMENT '健康目标(减重/增肌/控糖/维持等)',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户饮食偏好与禁忌表';

-- ==================== 插入示例数据 ====================

-- 示例用户
INSERT INTO users (user_id, nickname, age, gender, height, weight, activity_level) VALUES
('1001', '张三', 25, '男', 175.0, 70.0, '中度'),
('1002', '李四', 30, '女', 162.0, 55.0, '轻度'),
('1003', '王五', 22, '男', 180.0, 75.0, '重度'),
('1004', '赵六', 28, '女', 165.0, 58.0, '中度'),
('1005', '孙七', 35, '男', 178.0, 82.0, '轻度')
ON DUPLICATE KEY UPDATE user_id = users.user_id;

-- 示例食物营养数据
INSERT INTO food_nutrition (food_name, calories_per_100g, protein_g, fat_g, carb_g, fiber_g, category) VALUES
('米饭', 116.00, 2.60, 0.30, 25.90, 0.40, '主食'),
('鸡胸肉', 165.00, 31.00, 3.60, 0.00, 0.00, '肉类'),
('鸡蛋', 143.00, 12.60, 9.50, 0.70, 0.00, '蛋类'),
('牛奶', 61.00, 3.20, 3.30, 4.80, 0.00, '饮品'),
('苹果', 52.00, 0.30, 0.20, 13.80, 2.40, '水果'),
('香蕉', 89.00, 1.10, 0.30, 22.80, 2.60, '水果'),
('西兰花', 34.00, 2.80, 0.40, 6.60, 2.60, '蔬菜'),
('胡萝卜', 41.00, 0.90, 0.20, 9.60, 2.80, '蔬菜'),
('三文鱼', 208.00, 20.50, 13.20, 0.00, 0.00, '肉类'),
('豆腐', 82.00, 8.10, 3.70, 2.80, 0.40, '豆制品'),
('燕麦片', 377.00, 13.20, 7.10, 66.90, 10.60, '主食'),
('酸奶', 72.00, 2.50, 2.70, 9.30, 0.00, '饮品'),
('豆浆', 31.00, 2.90, 1.60, 1.20, 0.60, '饮品'),
('油条', 388.00, 6.90, 17.90, 51.00, 0.90, '主食'),
('面包', 265.00, 8.50, 3.20, 49.80, 1.70, '主食'),
('面条', 284.00, 8.30, 1.10, 58.20, 1.80, '主食'),
('饺子', 196.00, 7.00, 8.00, 26.00, 0.80, '主食'),
('盖浇饭', 166.00, 6.50, 5.20, 24.30, 0.60, '主食'),
('沙拉', 45.00, 2.50, 3.00, 5.00, 2.00, '蔬菜'),
('坚果', 607.00, 17.30, 54.30, 19.60, 7.00, '零食')
ON DUPLICATE KEY UPDATE id = food_nutrition.id;

-- 示例饮食记录 (2026年5月)
INSERT INTO diet_records (user_id, record_date, meal_type, food_name, amount, calories, notes) VALUES
('1001', '2026-05-01', '早餐', '豆浆+油条', 200, 420, ''),
('1001', '2026-05-01', '午餐', '米饭+青菜', 300, 380, ''),
('1001', '2026-05-01', '晚餐', '米饭+肉类', 350, 520, ''),
('1001', '2026-05-02', '早餐', '牛奶面包', 250, 320, ''),
('1001', '2026-05-02', '午餐', '面条', 350, 450, ''),
('1001', '2026-05-02', '晚餐', '粥', 200, 120, ''),
('1002', '2026-05-01', '早餐', '粥+鸡蛋', 200, 200, ''),
('1002', '2026-05-01', '午餐', '沙拉', 250, 150, ''),
('1002', '2026-05-01', '晚餐', '轻食', 280, 220, ''),
('1002', '2026-05-02', '早餐', '燕麦片', 50, 190, ''),
('1002', '2026-05-02', '午餐', '饺子', 300, 590, ''),
('1002', '2026-05-02', '晚餐', '酸奶', 200, 145, '')
ON DUPLICATE KEY UPDATE id = diet_records.id;

-- 示例用户偏好
INSERT INTO user_preferences (user_id, taste_preference, dietary_type, allergies, dislikes, health_goal) VALUES
('1001', '清淡', NULL, NULL, '油腻', '维持'),
('1002', '素食主义', '素食', '海鲜', '肉类', '减重'),
('1003', '喜辣', NULL, NULL, NULL, '增肌'),
('1004', '均衡', NULL, '花生,牛奶', NULL, '控糖'),
('1005', '无特殊', NULL, NULL, '生冷', '减重')
ON DUPLICATE KEY UPDATE id = user_preferences.id;
