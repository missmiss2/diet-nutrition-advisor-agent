from datetime import timedelta
from functools import lru_cache

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from utils.db import query_db
from utils.food import WEIGHT_NOTES, food_candidates, format_number, portion_values
from utils.meals import MealItem, diet_records, meal_details, month_dates, remove_meal, save_meal, today


@lru_cache(maxsize=1)
def _rag_service():
    from rag.rag_service import RagSummarizeService

    return RagSummarizeService()


@tool(description="从营养知识库查找与饮食问题相关的资料。")
def rag_summarize(query: str) -> str:
    return _rag_service().rag_summarize(query)


@tool(description="按标准食物名称查营养成分。grams 为克数，默认 100 克。若返回候选名称，先请用户确认食物或加工状态。")
def get_nutrition(food_name: str, grams: float = 100) -> str:
    food, suggestions = food_candidates(food_name)
    if food is None:
        if suggestions:
            return f"需要确认「{food_name}」的具体种类或生熟状态，可选：{'、'.join(suggestions)}。"
        return f"未找到{food_name}的营养数据，请确认名称或咨询专业营养师。"

    try:
        values = portion_values(food, grams)
    except ValueError as error:
        return str(error)
    form = WEIGHT_NOTES.get(food["food_name"])
    weight_label = f"{format_number(grams)}g" + (f"（{form}）" if form else "")
    parts = []
    for field, label, unit in (
        ("calories_per_100g", "热量", "kcal"), ("protein_g", "蛋白质", "g"),
        ("fat_g", "脂肪", "g"), ("carb_g", "碳水", "g"), ("fiber_g", "膳食纤维", "g"),
    ):
        if values[field] is not None:
            parts.append(f"{label}{format_number(values[field])}{unit}")
    return f"{food['food_name']}（{weight_label}）：{', '.join(parts)}"


@tool(description="查询当前登录用户的饮食偏好。user_id 使用系统附带的当前用户 ID。")
def get_diet_preference(user_id: str) -> str:
    row = query_db("SELECT * FROM user_preferences WHERE user_id = %s", (user_id,), fetch_one=True)
    if not row:
        return f"用户{user_id}暂无特殊饮食偏好记录，默认为均衡饮食"
    fields = {
        "taste_preference": "口味偏好", "dietary_type": "饮食类型",
        "allergies": "过敏原", "dislikes": "忌口", "health_goal": "健康目标",
    }
    return "，".join(f"{label}：{row[key]}" for key, label in fields.items() if row.get(key))


@tool(description="校验系统附带的当前用户 ID，以及查询该用户的昵称。")
def get_user_id(user_id: str) -> str:
    row = query_db("SELECT nickname FROM users WHERE user_id = %s", (user_id,), fetch_one=True)
    if row:
        return f"用户{user_id}存在，昵称：{row['nickname'] or '未设置'}"
    return f"用户{user_id}不存在，请确认用户ID是否正确"


@tool(description="获取当前月份，格式 YYYY-MM。")
def get_current_month() -> str:
    return today().strftime("%Y-%m")


@tool(description="获取对应日期，格式 YYYY-MM-DD。days_ago=0 为今天，days_ago=1 为昨天。")
def get_current_date(days_ago: int = 0) -> str:
    return (today() - timedelta(days=days_ago)).isoformat()


@tool(description="查询当前登录用户指定月份的饮食记录。month 格式为 YYYY-MM。")
def fetch_diet_record(user_id: str, month: str) -> str:
    try:
        start, end = month_dates(month)
    except ValueError:
        return "请提供 YYYY-MM 格式的有效月份。"
    rows = diet_records(user_id, start, end)
    if not rows:
        return f"未查询到用户{user_id}在{month}的饮食记录（该月没有任何记录）"
    total = sum(row["calories"] or 0 for row in rows)
    days = len({row["record_date"] for row in rows})
    details = [
        f"{row['record_date']} {row['meal_type']}：{row['food_name']}，{format_number(row['calories'] or 0)} kcal"
        for row in rows
    ]
    return (f"{month} 饮食记录：{days} 天，记录条数{len(rows)}条，总热量 {format_number(total)} kcal，"
            f"记录日均热量 {format_number(round(total / days, 2))} kcal。\n" + "\n".join(details))


@tool(description="用户明确需要生成个人饮食报告时，切换至报告模式。")
def fill_context_for_report():
    return "已切换到饮食报告模式"


@tool(description="用户明确表达个人减脂、减重或减肥目标时，切换至减重顾问模式。")
def switch_to_weight_loss_mode():
    return "已切换到减重顾问模式"


@tool(description="用户明确表达个人增肌目标时，切换至增肌顾问模式。")
def switch_to_muscle_gain_mode():
    return "已切换到增肌顾问模式"


@tool(description="用户询问通用营养原理或饮食误区时，切换至营养科普模式。")
def switch_to_nutrition_edu_mode():
    return "已切换到营养科普模式"


class MealWriteArguments(BaseModel):
    user_id: str = Field(description="系统给定的当前用户 ID")
    record_date: str = Field(description="实际用餐日期 YYYY-MM-DD")
    meal_type: str = Field(description="早餐、午餐、晚餐或零食")
    items: list[MealItem] = Field(description="每项包含食物名称 food_name 和食用克数 grams")


@tool(args_schema=MealWriteArguments, description="""为当前用户准备待确认的餐次记录。提供实际吃过的每种食物的 items，
每项包含 food_name 和 grams，日期用 YYYY-MM-DD，餐次为早餐、午餐、晚餐或零食。
系统按成分表计算热量。缺少名称、克数或加工状态时先询问。""")
def add_diet_record(user_id: str, record_date: str, meal_type: str,
                    food_name: str = "", amount: float = 0, calories: float = 0,
                    items: list[MealItem] | None = None):
    try:
        meal = meal_details(items) if items else (food_name, amount, calories)
        save_meal(user_id, record_date, meal_type, *meal)
        return f"已记录：{record_date} {meal_type}，{meal[0]}，{format_number(meal[2])} kcal"
    except ValueError as error:
        return f"记录失败：{error}"


@tool(args_schema=MealWriteArguments, description="""为当前用户准备待确认的餐次修改。items 是修改后完整的一餐，
每项包含 food_name 和 grams。日期用 YYYY-MM-DD，餐次为早餐、午餐、晚餐或零食。""")
def update_diet_record(user_id: str, record_date: str, meal_type: str,
                       new_food_name: str = "", new_amount: float = 0, new_calories: float = 0,
                       items: list[MealItem] | None = None):
    try:
        meal = meal_details(items) if items else (new_food_name, new_amount, new_calories)
        save_meal(user_id, record_date, meal_type, *meal, replace=True)
        return f"已修改：{record_date} {meal_type}，{meal[0]}，{format_number(meal[2])} kcal"
    except ValueError as error:
        return f"修改失败：{error}"


@tool(description="为当前用户准备删除一条饮食记录。必须提供 YYYY-MM-DD 格式的日期和确定的餐次。")
def delete_diet_record(user_id: str, record_date: str, meal_type: str):
    try:
        remove_meal(user_id, record_date, meal_type)
        return f"已删除：{record_date} {meal_type}的记录"
    except ValueError as error:
        return f"删除失败：{error}"


get_weather = get_nutrition
get_user_location = get_diet_preference
