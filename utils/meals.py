"""Validated meal writes and reusable diet history queries."""

from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import json
import re
from typing import TypedDict

from pymysql import IntegrityError

from utils.db import execute_db, query_db
from utils.food import food_by_id, food_candidates, format_number, positive_grams, round_number

MEALS = ("早餐", "午餐", "晚餐", "零食")
_DATE_AND_MEAL = r"(今天|昨天|\d{4}-\d{2}-\d{2})\s*的?\s*(早餐|午餐|晚餐|零食)"
_DIRECT_MEAL = re.compile(
    r"^(?:请\s*)?(?:(?:帮我|给我)\s*)?(?:记录(?:一下)?|记一下|记一笔)[\s，,]*(?:我\s*)?"
    + _DATE_AND_MEAL + r"[\s：:，,]*(?:吃了|喝了)?\s*(.+)$"
)
_DIRECT_EDIT = re.compile(
    r"^(?:请\s*)?(?:帮我\s*)?(?:修改|更新|把)\s*"
    + _DATE_AND_MEAL + r"(?:的?记录)?[\s：:，,]*(?:改为|改成|更正为)\s*(.+)$"
)
_DIRECT_DELETE = re.compile(
    r"^(?:请\s*)?(?:帮我\s*)?(?:把\s*)?"
    + _DATE_AND_MEAL + r"\s*(?:那条|的)?(?:记录)?(?:删了|删掉|删除)(?:吧)?$"
)
_QUANTITY_FIRST = re.compile(r"(\d+(?:\.\d+)?)\s*(?:克|g)\s*([^\d]+)", re.I)
_FOOD_FIRST = re.compile(r"([^\d]+?)\s*(\d+(?:\.\d+)?)\s*(?:克|g)", re.I)


class MealItem(TypedDict):
    food_name: str
    grams: float


class MealChangedError(ValueError):
    """A meal was updated or replaced after it was selected."""


def today():
    return datetime.now(timezone(timedelta(hours=8))).date()


def month_dates(month):
    start = date.fromisoformat(f"{month}-01")
    return start, start.replace(day=monthrange(start.year, start.month)[1])


def diet_records(user_id, start, end):
    return query_db(
        """SELECT id, revision, ingredients, record_date, meal_type, food_name, amount, calories
        FROM diet_records WHERE user_id = %s AND record_date BETWEEN %s AND %s
        ORDER BY record_date, meal_type""",
        (user_id, start, end),
    )


def meal_totals(items):
    name, amount, calories, _ = meal_details(items)
    return name, amount, calories


def meal_details(items):
    if not 1 <= len(items) <= 10:
        raise ValueError("每次可以记录 1 到 10 种食物。")
    amount = Decimal(0)
    calories = Decimal(0)
    labels = []
    ingredients = []
    for item in items:
        grams = positive_grams(item["grams"])
        if "food_id" in item:
            food = food_by_id(item["food_id"])
            choices = []
        else:
            food, choices = food_candidates(item["food_name"])
        if food is None:
            hint = f"。请选择：{'、'.join(choices)}" if choices else ""
            raise ValueError(f"请确认食物「{item.get('food_name', '所选条目')}」的成分表名称{hint}。")
        amount += grams
        calories += food["calories_per_100g"] * grams / 100
        labels.append(f"{food['food_name']} {format_number(grams)}g")
        ingredients.append({"food_name": food["food_name"], "grams": format_number(grams)})
    return " + ".join(labels), positive_grams(amount), round_number(calories), ingredients


def editable_ingredients(record, food_by_name):
    """Recover old generated descriptions or use stored ingredient quantities."""
    if record["ingredients"] is not None:
        return json.loads(record["ingredients"])

    ingredients = []
    total_grams = Decimal(0)
    for part in record["food_name"].split(" + "):
        match = re.fullmatch(r"(.+) (\d+(?:\.\d+)?)g", part)
        if not match or match[1] not in food_by_name:
            return []
        total_grams += Decimal(match[2])
        ingredients.append({"food_name": match[1], "grams": match[2]})
    return ingredients if total_grams == record["amount"] else []


def _meal_date(record_date, meal_type):
    parsed_date = date.fromisoformat(record_date)
    if meal_type not in MEALS:
        raise ValueError("请选择有效餐次。")
    if parsed_date > today():
        raise ValueError("请为饮食记录选择今天或以前的日期。")
    return parsed_date


def prepare_meal_action(action, args, *, user_id):
    record_date = args["record_date"]
    meal_type = args["meal_type"]
    _meal_date(record_date, meal_type)
    proposal = {"action": action, "record_date": record_date, "meal_type": meal_type}
    if action in {"update_diet_record", "delete_diet_record"}:
        current = query_db(
            """SELECT id, revision, food_name FROM diet_records
            WHERE user_id=%s AND record_date=%s AND meal_type=%s""",
            (user_id, record_date, meal_type), fetch_one=True,
        )
        if not current:
            raise ValueError(f"未找到{record_date} {meal_type}的饮食记录。")
        proposal.update(expected=(current["id"], current["revision"]), previous_food=current["food_name"])
    if action != "delete_diet_record":
        items = args.get("items")
        if not items:
            raise ValueError("请先确认每种食物的名称和克数。")
        name, grams, calories, ingredients = meal_details(items)
        if len(name) > 100:
            raise ValueError("餐次描述过长，可在饮食报告中手动记录。")
        proposal.update(food_name=name, amount=grams, calories=calories, ingredients=ingredients)
    return proposal


def explicit_meal_request(question):
    """Parse a complete write instruction for one specified meal."""
    cleaned = question.strip().rstrip("。！!")
    for action, pattern in (
        ("add_diet_record", _DIRECT_MEAL), ("update_diet_record", _DIRECT_EDIT),
        ("delete_diet_record", _DIRECT_DELETE),
    ):
        matched = pattern.fullmatch(cleaned)
        if matched:
            break
    if not matched:
        return None
    requested_day, meal, *foods = matched.groups()
    current_day = today()
    day = {"今天": current_day, "昨天": current_day - timedelta(days=1)}.get(requested_day)
    args = {"record_date": day.isoformat() if day else requested_day, "meal_type": meal}
    if not foods:
        return action, args
    items = []
    for entry in re.split(r"[、，,+＋]|和|以及", foods[0]):
        part = entry.strip()
        first = _QUANTITY_FIRST.fullmatch(part)
        if first:
            grams, name = first.groups()
        else:
            second = _FOOD_FIRST.fullmatch(part)
            if not second:
                return None
            name, grams = second.groups()
        items.append({"food_name": name.strip(), "grams": Decimal(grams)})
    args["items"] = items
    return action, args


def apply_meal_action(user_id, proposal):
    day = proposal["record_date"]
    meal = proposal["meal_type"]
    expected = proposal.get("expected")
    if proposal["action"] in {"update_diet_record", "delete_diet_record"} and expected is None:
        raise MealChangedError("这条确认已过期，请重新发起操作。")
    if proposal["action"] == "delete_diet_record":
        remove_meal(user_id, day, meal, expected=expected)
        return f"已删除 {day} {meal}。"
    replace = proposal["action"] == "update_diet_record"
    save_meal(user_id, day, meal, proposal["food_name"], proposal["amount"],
              proposal["calories"], proposal.get("ingredients"), replace=replace, expected=expected)
    return f"已{'更新' if replace else '记录'} {day} {meal}，{format_number(proposal['calories'])} kcal。"


def _energy(value):
    try:
        calories = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("热量须为有效数字。") from None
    if not calories.is_finite() or not Decimal(0) <= calories <= Decimal("99999.99"):
        raise ValueError("热量须在 0 到 99999.99 kcal 之间。")
    return round_number(calories)


def save_meal(user_id, record_date, meal_type, food_name, amount, calories, ingredients=None,
              *, replace=False, expected=None):
    parsed_date = _meal_date(record_date, meal_type)
    name = food_name.strip()
    if not 1 <= len(name) <= 100:
        raise ValueError("食物描述须在 1 到 100 个字符之间。")
    payload = json.dumps(ingredients, ensure_ascii=False) if ingredients is not None else None
    values = (name, positive_grams(amount), _energy(calories), payload)
    key = (user_id, parsed_date, meal_type)
    if replace:
        _mutate_existing(
            """UPDATE diet_records SET food_name=%s, amount=%s, calories=%s, ingredients=%s,
            revision=revision+1 WHERE user_id=%s AND record_date=%s AND meal_type=%s""",
            values + key, expected, record_date, meal_type,
        )
        return
    try:
        execute_db(
            """INSERT INTO diet_records (user_id, record_date, meal_type, food_name, amount, calories, ingredients)
            VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            key + values,
        )
    except IntegrityError as error:
        if error.args[0] == 1062:
            raise ValueError("该日期和餐次已有记录。可以在饮食报告中修改这条记录。") from None
        raise


def remove_meal(user_id, record_date, meal_type, *, expected=None):
    parsed_date = _meal_date(record_date, meal_type)
    _mutate_existing(
        "DELETE FROM diet_records WHERE user_id=%s AND record_date=%s AND meal_type=%s",
        (user_id, parsed_date, meal_type), expected, record_date, meal_type,
    )


def _mutate_existing(statement, params, expected, record_date, meal_type):
    if expected is not None:
        statement += " AND id=%s AND revision=%s"
        params += tuple(expected)
    if not execute_db(statement, params):
        if expected is not None:
            raise MealChangedError("这条餐次记录已变化，请重新选择并确认。")
        raise ValueError(f"未找到{record_date} {meal_type}的饮食记录。")
