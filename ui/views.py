from collections import Counter
from datetime import timedelta
from decimal import Decimal

import altair as alt
import pandas as pd
import streamlit as st
from pymysql import MySQLError

from utils.food import ALIASES, WEIGHT_NOTES, food_catalog, format_number, normalize_name, portion_values
from utils.meals import (
    MEALS, diet_records, editable_ingredients, meal_details, month_dates, remove_meal, save_meal, today,
)


@st.cache_data(ttl=90, show_spinner=False)
def _catalog():
    return food_catalog()


def food_page(go_to):
    st.title("食物成分库")
    st.caption("按名称或分类查找食物，并按实际食用克数换算。")
    catalog = _catalog()
    if not catalog:
        st.info("食物库暂无数据。")
        return

    search_col, category_col = st.columns([2, 1])
    search = search_col.text_input("搜索食物", placeholder="例如 番茄、藜麦、鸡胸肉", max_chars=50)
    categories = sorted({row["category"] or "未分类" for row in catalog})
    category = category_col.selectbox("分类", ["全部分类", *categories], key="food_category")
    entered = normalize_name(search)
    query = ALIASES.get(entered, entered).casefold()
    matches = [
        row for row in catalog
        if (category == "全部分类" or (row["category"] or "未分类") == category)
        and (not query or query in normalize_name(row["food_name"]).casefold())
    ]
    if not matches:
        st.info("没有符合条件的食物。可以缩短关键词或切换分类。")
        return
    if not query and category == "全部分类":
        matches.sort(key=lambda row: (row["food_name"] != "米饭", row["id"]))

    display = _food_table(matches)
    panel, detail = st.columns([1.3, 1], gap="large")
    with panel:
        st.subheader(f"食物列表 · {len(matches)} 项")
        st.dataframe(display, hide_index=True, width="stretch", height=420)
    with detail:
        with st.container(key="food_detail"):
            names = {row["food_name"]: row for row in matches}
            name = st.selectbox("选择食物", names.keys(), key="catalog_food")
            chosen = names[name]
            grams = st.number_input("食用量（克）", min_value=0.01, max_value=9999.99,
                                    value=100.0, step=10.0)
            values = portion_values(chosen, grams)
            st.subheader(name)
            form = WEIGHT_NOTES.get(name)
            st.caption(f"{format_number(grams)} 克" + (f" · {form}" if form else " · 按成分表口径"))
            st.metric("热量", _value(values["calories_per_100g"], "kcal"))
            with st.container(key="food_macros"):
                protein, fat, carb = st.columns(3)
                protein.metric("蛋白质", _value(values["protein_g"], "g"))
                fat.metric("脂肪", _value(values["fat_g"], "g"))
                carb.metric("碳水", _value(values["carb_g"], "g"))
            st.caption(f"膳食纤维  {_value(values['fiber_g'], 'g')}")
            if chosen["source_url"]:
                st.link_button("USDA 成分数据来源", chosen["source_url"])
            else:
                st.caption("数据来源为项目食物成分库。")
            if st.button("记入饮食", icon=":material/add:", type="primary", width="stretch"):
                st.session_state["meal_prefill"] = {"food_id": chosen["id"], "grams": grams}
                go_to("饮食报告")


def _value(value, unit):
    return "—" if value is None else f"{format_number(value)} {unit}"


def _food_table(rows):
    return pd.DataFrame([
        {
            "食物": row["food_name"],
            "分类": row["category"] or "未分类",
            "热量 / 100g": float(row["calories_per_100g"]),
            "蛋白质 / 100g": float(row["protein_g"]) if row["protein_g"] is not None else None,
        }
        for row in rows
    ])


def report_page(user_id, request_report):
    st.title("饮食报告")
    st.caption("查看已记录餐次的热量趋势、餐次分布和饮食明细。")
    prefill = st.session_state.get("meal_prefill")
    open_form = st.session_state.pop("open_add_meal", False) or bool(prefill)
    with st.expander("添加饮食记录", expanded=open_form, icon=":material/add_circle:"):
        _add_meal(user_id, prefill)

    period_col, report_col = st.columns([2.6, 1])
    with period_col:
        period = st.segmented_control("统计范围", ["本月", "近 7 天", "近 30 天", "自选日期"],
                                      default="近 30 天")
    with report_col:
        st.write("")
        if st.button("生成本月 AI 报告", icon=":material/auto_awesome:", width="stretch"):
            request_report()

    end = today()
    if period == "自选日期":
        dates = st.date_input("选择起止日期", (end - timedelta(days=29), end), max_value=end)
        if len(dates) != 2:
            st.info("请选择结束日期。")
            return
        start, end = dates
    elif period == "本月":
        start, _ = month_dates(end.strftime("%Y-%m"))
    else:
        start = end - timedelta(days=6 if period == "近 7 天" else 29)

    rows = diet_records(user_id, start, end)
    st.caption(f"{start:%Y-%m-%d} 至 {end:%Y-%m-%d} · 日均仅统计有记录的日期")
    if not rows:
        st.info("这段时间暂无饮食记录。可以添加一餐或切换日期范围。")
        return

    _report_charts(rows)
    _record_table(user_id, rows)


def _add_meal(user_id, prefill):
    foods = {row["id"]: row["food_name"] for row in _catalog()}
    if not foods:
        st.info("食物库暂无数据。")
        return
    prefill = prefill or {}
    prefilled_id = prefill.get("food_id")
    food_ids = list(foods)
    with st.form("add_meal"):
        name_col, amount_col = st.columns([2, 1])
        food_id = name_col.selectbox(
            "食物", food_ids, index=food_ids.index(prefilled_id) if prefilled_id in foods else None,
            format_func=foods.__getitem__, placeholder="搜索或选择条目", key="meal_food",
        )
        grams = amount_col.number_input("食用量（克）", min_value=0.01, max_value=9999.99,
                                        value=float(prefill.get("grams", 100)), step=10.0)
        date_col, meal_col = st.columns(2)
        day = date_col.date_input("日期", today(), max_value=today())
        meal = meal_col.selectbox("餐次", MEALS, key="meal_type")
        submitted = st.form_submit_button("保存记录", type="primary")
    if submitted:
        if food_id is None:
            st.error("请先选择食物。")
            return
        try:
            details = meal_details([{"food_id": food_id, "grams": grams}])
            save_meal(user_id, day.isoformat(), meal, *details)
        except ValueError as error:
            st.error(str(error))
        else:
            st.session_state.pop("meal_prefill", None)
            st.session_state["notice"] = f"已记录 {day} {meal}，{format_number(details[2])} kcal。"
            st.rerun()


def _report_charts(rows):
    daily = Counter()
    meals = Counter()
    for row in rows:
        daily[row["record_date"]] += row["calories"] or Decimal(0)
        meals[row["meal_type"]] += 1
    total = sum(daily.values())
    days, average, energy = st.columns(3)
    days.metric("记录天数", f"{len(daily)} 天")
    average.metric("记录日均热量", f"{format_number(round(total / len(daily), 2))} kcal")
    energy.metric("总记录热量", f"{format_number(total)} kcal")

    trend_col, meals_col = st.columns([1.65, 1], gap="large")
    with trend_col:
        st.subheader("热量趋势")
        daily_df = pd.DataFrame({"日期": list(daily), "热量": [float(value) for value in daily.values()]})
        chart = alt.Chart(daily_df).mark_bar(color="#467859", cornerRadiusTopLeft=4,
                                            cornerRadiusTopRight=4).encode(
            x=alt.X("日期:T", axis=alt.Axis(format="%m-%d", labelAngle=0, title=None)),
            y=alt.Y("热量:Q", title="kcal"),
            tooltip=[alt.Tooltip("日期:T", format="%Y-%m-%d"), alt.Tooltip("热量:Q", format=".2f")],
        ).properties(height=242)
        st.altair_chart(chart, width="stretch")
    with meals_col:
        st.subheader("餐次分布")
        meal_df = pd.DataFrame({"餐次": list(meals), "记录数": list(meals.values())})
        ring = alt.Chart(meal_df).mark_arc(innerRadius=57, outerRadius=88).encode(
            theta="记录数:Q",
            color=alt.Color("餐次:N", scale=alt.Scale(domain=list(MEALS),
                            range=["#6F926A", "#E5BA73", "#386956", "#A7B490"]),
                            legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["餐次:N", "记录数:Q"],
        ).properties(height=242)
        st.altair_chart(ring, width="stretch")


def _record_table(user_id, rows):
    st.subheader("饮食明细")
    recent = list(reversed(rows))
    frame = pd.DataFrame([{
        "日期": row["record_date"].isoformat(),
        "餐次": row["meal_type"],
        "食物": row["food_name"],
        "份量": float(row["amount"] or 0),
        "热量（kcal）": float(row["calories"] or 0),
    } for row in recent])
    st.dataframe(frame, width="stretch", hide_index=True, height=294)

    # Protect spreadsheet formulas when exporting user-entered descriptions.
    csv = frame.copy()
    csv["食物"] = csv["食物"].map(lambda value: "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value)
    st.download_button("导出 CSV", csv.to_csv(index=False).encode("utf-8-sig"),
                       "diet-records.csv", mime="text/csv", icon=":material/download:")

    with st.expander("修改或删除记录", icon=":material/edit:"):
        choices = {(row["record_date"].isoformat(), row["meal_type"]): row for row in recent}
        day, meal = st.selectbox("选择记录", choices, format_func=lambda key: " · ".join(key))
        row = choices[(day, meal)]
        expected = (row["id"], row["revision"])
        widget_id = f"{row['id']}_{row['revision']}"
        _edit_meal(user_id, day, meal, row, expected, widget_id)
        confirm = st.checkbox("确认删除所选记录", key=f"remove_{widget_id}")
        if st.button("删除记录", disabled=not confirm, key=f"delete_meal_{widget_id}"):
            try:
                remove_meal(user_id, day, meal, expected=expected)
            except ValueError as error:
                st.error(str(error))
            else:
                st.session_state["notice"] = "已删除饮食记录。"
                st.rerun()


def _edit_meal(user_id, day, meal, row, expected, widget_id):
    food_by_name = {food["food_name"]: food["id"] for food in _catalog()}
    ingredients = editable_ingredients(row, food_by_name)
    can_calculate = bool(ingredients) and all(item["food_name"] in food_by_name for item in ingredients)
    manual = not can_calculate or st.checkbox("手动填写热量", key=f"manual_{widget_id}")
    with st.form(f"edit_meal_{widget_id}_{manual}"):
        if manual:
            st.caption(f"当前记录为 {format_number(row['calories'] or 0)} kcal。改份量或食物时请填写新热量。")
            name = st.text_input("食物描述", value=row["food_name"], max_chars=100)
            amount_col, energy_col = st.columns(2)
            amount = amount_col.number_input("份量", min_value=0.01, max_value=9999.99,
                                             value=max(0.01, float(row["amount"] or 0)), step=1.0)
            calories = energy_col.number_input("新热量（kcal）", min_value=0.0, max_value=99999.99,
                                               value=None, step=1.0)
        else:
            st.caption("保存后按食物成分表和新份量重新计算热量。")
            names = list(food_by_name)
            items = []
            for index, item in enumerate(ingredients, 1):
                food_col, grams_col = st.columns([2, 1])
                food_name = food_col.selectbox(
                    f"食物 {index}", names, index=names.index(item["food_name"]),
                )
                grams = grams_col.number_input(f"份量 {index}（克）", min_value=0.01, max_value=9999.99,
                                               value=float(item["grams"]), step=1.0)
                items.append({"food_id": food_by_name[food_name], "grams": grams})
        edit = st.form_submit_button("保存修改")
    if not edit:
        return
    try:
        if manual:
            if calories is None and (name.strip() != row["food_name"] or Decimal(str(amount)) != row["amount"]):
                raise ValueError("请填写修改后的热量。")
            details = (name, amount, (row["calories"] or 0) if calories is None else calories)
        else:
            details = meal_details(items)
        save_meal(user_id, day, meal, *details, replace=True, expected=expected)
    except ValueError as error:
        st.error(str(error))
    else:
        st.session_state["notice"] = "已更新饮食记录。"
        st.rerun()
