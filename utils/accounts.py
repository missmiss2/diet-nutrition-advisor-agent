import re
from secrets import compare_digest

import bcrypt
from pymysql import IntegrityError

from utils.db import execute_db, query_db

PROFILE_FIELDS = "user_id, nickname, age, gender, height, weight"


def _hash_password(password):
    encoded = password.encode("utf-8")
    if len(password) < 6 or len(encoded) > 72:
        raise ValueError("密码至少 6 个字符，UTF-8 编码最长 72 字节。")
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")


def _password_matches(password, stored):
    if not stored:
        return False
    supplied = password.encode("utf-8")
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(supplied, stored.encode("utf-8"))
        except ValueError:
            return False
    return compare_digest(supplied, stored.encode("utf-8"))


def authenticate(user_id, password):
    user = query_db(
        f"SELECT {PROFILE_FIELDS}, password FROM users WHERE user_id=%s",
        (user_id.strip(),), fetch_one=True,
    )
    if not user:
        return None
    stored = user.pop("password")
    if not _password_matches(password, stored) and not _password_matches(password.strip(), stored):
        return None
    return user


def register(user_id, nickname, password, confirmation):
    user_id = user_id.strip()
    nickname = nickname.strip()
    if not re.fullmatch(r"[\w-]{3,20}", user_id):
        raise ValueError("用户 ID 须为 3 到 20 个字符，可用文字、数字、下划线和短横线。")
    if not 1 <= len(nickname) <= 50:
        raise ValueError("昵称长度须在 1 到 50 个字符之间。")
    if password != confirmation:
        raise ValueError("两次输入的密码不一致。")
    hashed = _hash_password(password)
    try:
        execute_db("INSERT INTO users (user_id, nickname, password) VALUES (%s, %s, %s)",
                   (user_id, nickname, hashed))
    except IntegrityError as error:
        if error.args[0] == 1062:
            raise ValueError("该用户 ID 已被注册。") from None
        raise


def save_profile(user_id, nickname, age, gender, height, weight):
    nickname = nickname.strip()
    if not 1 <= len(nickname) <= 50:
        raise ValueError("昵称长度须在 1 到 50 个字符之间。")
    execute_db(
        "UPDATE users SET nickname=%s, age=%s, gender=%s, height=%s, weight=%s WHERE user_id=%s",
        (nickname, age, gender, height, weight, user_id),
    )
    return {"user_id": user_id, "nickname": nickname, "age": age,
            "gender": gender, "height": height, "weight": weight}


def change_password(user_id, old, new, confirmation):
    if new != confirmation:
        raise ValueError("两次输入的新密码不一致。")
    row = query_db("SELECT password FROM users WHERE user_id=%s", (user_id,), fetch_one=True)
    if not row or not _password_matches(old, row["password"]):
        raise ValueError("原密码错误。")
    changed = execute_db(
        "UPDATE users SET password=%s WHERE user_id=%s AND BINARY password=%s",
        (_hash_password(new), user_id, row["password"]),
    )
    if not changed:
        raise ValueError("密码刚刚发生变化，请重新登录后再试。")


def get_preferences(user_id):
    return query_db("SELECT * FROM user_preferences WHERE user_id=%s", (user_id,), fetch_one=True) or {}


def save_preferences(user_id, taste, diet, goal, allergies, dislikes):
    execute_db(
        """INSERT INTO user_preferences
        (user_id, taste_preference, dietary_type, health_goal, allergies, dislikes)
        VALUES (%s, %s, %s, %s, %s, %s) AS incoming
        ON DUPLICATE KEY UPDATE taste_preference=incoming.taste_preference,
            dietary_type=incoming.dietary_type, health_goal=incoming.health_goal,
            allergies=incoming.allergies, dislikes=incoming.dislikes""",
        (user_id, taste.strip() or "均衡", diet.strip(), goal.strip(), allergies.strip(), dislikes.strip()),
    )
