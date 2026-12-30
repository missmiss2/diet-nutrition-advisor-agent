"""Lookup and portion scaling for values stored per 100 grams."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from unicodedata import normalize

from utils.db import query_db

ALIASES = {
    "鸡蛋(全蛋)": "鸡蛋",
    "全蛋": "鸡蛋",
    "熟米饭": "米饭",
    "白米饭": "米饭",
    "番茄": "西红柿",
    "马铃薯": "土豆",
    "地瓜": "红薯",
    "卷心菜": "洋白菜",
    "猕猴桃(奇异果)": "猕猴桃",
    "奇异果": "猕猴桃",
    "黑木耳(干)": "木耳(干)",
    "干黑木耳": "木耳(干)",
    "熟面条": "面条(煮)",
    "干面条": "面条(干)",
    "熟藜麦": "藜麦(煮熟)",
    "糙米饭": "糙米饭(煮熟)",
    "煮毛豆": "毛豆(煮熟)",
}

# A short request can refer to several different preparation states or cuts.
CHOICES = {
    "猪肉": ("猪肉(瘦)", "猪肉(肥瘦)"),
    "黑木耳": ("木耳(干)", "木耳(煮熟)"),
    "木耳": ("木耳(干)", "木耳(煮熟)"),
    "面条": ("面条(干)", "面条(煮)"),
    "玉米": ("玉米(鲜)", "玉米(干)"),
}

WEIGHT_NOTES = {
    "米饭": "熟重",
    "大米(生)": "生重",
    "糙米饭(煮熟)": "熟重",
    "燕麦": "干重",
    "燕麦片": "干重",
    "面条": "干重",
    "面条(干)": "干重",
    "面条(煮)": "熟重",
    "木耳(干)": "干重",
}

FOOD_FIELDS = """
    id, food_name, category, calories_per_100g, protein_g, fat_g, carb_g, fiber_g, source_url
"""
NUTRIENTS = ("calories_per_100g", "protein_g", "fat_g", "carb_g", "fiber_g")


def normalize_name(name):
    text = normalize("NFKC", name).strip()
    return "".join(text.split())


def food_catalog():
    return query_db(f"SELECT {FOOD_FIELDS} FROM food_nutrition ORDER BY category, food_name")


def food_by_id(food_id):
    return query_db(f"SELECT {FOOD_FIELDS} FROM food_nutrition WHERE id = %s",
                    (food_id,), fetch_one=True)


def food_candidates(name):
    """Return an exact match, or names for the user to disambiguate."""
    name = normalize_name(name)
    if name in CHOICES:
        options = CHOICES[name]
        placeholders = ", ".join(["%s"] * len(options))
        rows = query_db(
            f"SELECT food_name FROM food_nutrition WHERE food_name IN ({placeholders})",
            options,
        )
        return None, [row["food_name"] for row in rows]

    exact = ALIASES.get(name, name)
    if not exact or len(exact) > 50:
        return None, []
    row = query_db(
        f"SELECT {FOOD_FIELDS} FROM food_nutrition WHERE food_name = %s",
        (exact,),
        fetch_one=True,
    )
    if row:
        return row, []

    # Suggest matching labels only. A substring match cannot supply nutrition values.
    if len(name) < 2:
        return None, []
    suggestions = query_db(
        """SELECT food_name FROM food_nutrition WHERE LOCATE(%s, food_name) > 0
        ORDER BY LOCATE(%s, food_name), CHAR_LENGTH(food_name), food_name LIMIT 5""",
        (name, name),
    )
    return None, [item["food_name"] for item in suggestions]


def positive_grams(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("食用量须为有效的克数。") from None
    if not amount.is_finite() or not Decimal("0.01") <= amount <= Decimal("9999.99"):
        raise ValueError("食用量须在 0.01 到 9999.99 克之间。")
    return round_number(amount)


def round_number(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def format_number(value):
    return format(Decimal(str(value)).normalize(), "f")


def portion_values(food, grams):
    fraction = positive_grams(grams) / 100
    return {name: round_number(food[name] * fraction) if food[name] is not None else None
            for name in NUTRIENTS}
