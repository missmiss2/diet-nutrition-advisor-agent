"""饮食营养顾问 Agent 项目 —— 自动化测试

运行： python eval/project_test.py
产出：终端 PASS/FAIL 摘要 + eval/test_report_latest.md
"""
import os
import re
import sys
import json
import traceback
from datetime import datetime
from uuid import uuid4

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE)
sys.path.insert(0, BASE)

from dotenv import load_dotenv
load_dotenv()

RESULTS = []          # (编号, 名称, 状态, 详情)
NOTES = []


def record(tid, name, status, detail=""):
    RESULTS.append({"id": tid, "name": name, "status": status, "detail": detail})
    print(f"[{status}] {tid} {name} :: {detail}")


def ok(tid, name, detail=""):
    record(tid, name, "PASS", detail)


def bad(tid, name, detail=""):
    record(tid, name, "FAIL", detail)


def warn(tid, name, detail=""):
    record(tid, name, "WARN", detail)


# ============ 日志增量读取 ============
LOGDIR = os.path.join(BASE, "logs")


def latest_log():
    files = [os.path.join(LOGDIR, f) for f in os.listdir(LOGDIR) if f.endswith(".log")]
    return max(files, key=os.path.getmtime) if files else None


def log_size():
    p = latest_log()
    return os.path.getsize(p) if p else 0


def log_delta(start):
    p = latest_log()
    if not p:
        return ""
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        f.seek(start)
        return f.read()


THINK_RE = re.compile(r"(?:思考|行动|工具调用参数)[：:]|先调用(?:工具|[a-z_]+)")


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


# ============ 0. 环境 ============
def test_env():
    section("0. 环境与基础数据")
    import pymysql
    try:
        conn = pymysql.connect(host=os.getenv("DB_HOST"), port=int(os.getenv("DB_PORT", 3306)),
                               user=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"),
                               database=os.getenv("DB_NAME"), charset="utf8mb4",
                               cursorclass=pymysql.cursors.DictCursor)
        with conn.cursor() as cur:
            cur.execute("SHOW TABLES")
            tables = [list(r.values())[0] for r in cur.fetchall()]
        conn.close()
        ok("E1", "MySQL 连接", f"表 {len(tables)} 张: {tables}")
    except Exception as e:
        bad("E1", "MySQL 连接", str(e))
        return

    try:
        import model.factory as mf
        from rag.vector_store import VectorStoreService
        vs = VectorStoreService()
        n = vs.vector_store._collection.count()
        if n > 0:
            ok("E2", "向量库文档数", f"{n} 个分片")
        else:
            bad("E2", "向量库文档数", "集合为空，RAG 不可用")
    except Exception as e:
        bad("E2", "向量库文档数", str(e)[:200])

    try:
        from model.factory import chat_model
        r = chat_model.invoke("只回答两个字：通过")
        ok("E3", "大模型连通", f"模型={getattr(chat_model,'model_name',None)} 回复={r.content!r}")
    except Exception as e:
        bad("E3", "大模型连通", str(e)[:200])


# ============ 1. 工具层 ============
def test_tools(test_user):
    section("1. 工具层单测")
    import model.factory  # 触发 base_http_api_url
    from agent.tools.agent_tools import (
        get_current_date, get_current_month, get_nutrition, get_diet_preference,
        get_user_id, add_diet_record, fetch_diet_record, update_diet_record,
        delete_diet_record,
    )
    import pymysql

    tz = dict(host=os.getenv("DB_HOST"), port=int(os.getenv("DB_PORT", 3306)),
              user=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"),
              database=os.getenv("DB_NAME"), charset="utf8mb4",
              cursorclass=pymysql.cursors.DictCursor)

    def rows(sql, params=()):
        c = pymysql.connect(**tz)
        try:
            with c.cursor() as cur:
                cur.execute(sql, params)
                return cur.fetchall()
        finally:
            c.close()

    today = datetime.now().strftime("%Y-%m-%d")
    # T1/T2 日期
    try:
        d0 = get_current_date.func(0)
        if d0 == today:
            ok("T1", "get_current_date(0)", f"返回 {d0}，与今天一致")
        else:
            bad("T1", "get_current_date(0)", f"返回 {d0}，期望 {today}")
        d1 = get_current_date.func(1)
        ok("T2", "get_current_date(1)", f"返回 {d1}")
    except Exception as e:
        bad("T1", "get_current_date", str(e)[:150])

    # T3 月份
    try:
        m = get_current_month.func()
        exp = datetime.now().strftime("%Y-%m")
        (ok if m == exp else bad)("T3", "get_current_month", f"返回 {m}，期望 {exp}")
    except Exception as e:
        bad("T3", "get_current_month", str(e)[:150])

    # T4 营养查询-正常
    try:
        r = get_nutrition.func("鸡蛋")
        (ok if ("热量" in r and "kcal" in r) else bad)("T4", "get_nutrition(鸡蛋)", r[:80])
    except Exception as e:
        bad("T4", "get_nutrition(鸡蛋)", str(e)[:150])

    # T5 营养查询-不存在
    try:
        r = get_nutrition.func("完全不存在的食物ZZZ")
        if "未找到" in r:
            ok("T5", "get_nutrition(不存在)", r[:80])
        else:
            bad("T5", "get_nutrition(不存在)", f"疑似编造: {r[:80]}")
    except Exception as e:
        bad("T5", "get_nutrition(不存在)", str(e)[:150])

    # T6 偏好
    try:
        r = get_diet_preference.func(test_user)
        ok("T6", "get_diet_preference", r[:80])
    except Exception as e:
        bad("T6", "get_diet_preference", str(e)[:150])

    # T7 用户ID存在
    try:
        r = get_user_id.func(test_user)
        (ok if "不存在" not in r else bad)("T7", "get_user_id(已存在)", f"返回 {r}")
    except Exception as e:
        bad("T7", "get_user_id(已存在)", str(e)[:150])

    # T8 关键：不存在的用户是否被自动创建（脏数据）
    ghost = "ghost_qa_9999"
    try:
        r = get_user_id.func(ghost)
        after = rows("SELECT user_id FROM users WHERE user_id=%s", (ghost,))
        if not after:
            ok("T8", "get_user_id(不存在用户)不写库", f"返回 {r}")
        else:
            bad("T8", "get_user_id 静默创建用户", f"库中存在用户 {after}")
    except Exception as e:
        bad("T8", "get_user_id(不存在用户)", str(e)[:150])

    # T9 记录闭环
    U = test_user
    try:
        add = add_diet_record.func(U, today, "早餐", "测试-鸡蛋2个", 100.0, 143.0)
        got = rows("SELECT food_name, calories FROM diet_records WHERE user_id=%s", (U,))
        if got and got[0]["food_name"] == "测试-鸡蛋2个":
            ok("T9", "add_diet_record 写入", f"返回「{add}」，库中 {got}")
        else:
            bad("T9", "add_diet_record 写入", f"返回「{add}」但库中只有 {got}（假成功）")
    except Exception as e:
        bad("T9", "add_diet_record 写入", str(e)[:150])

    # T10 fetch 有数据
    try:
        r = fetch_diet_record.func(U, today[:7])
        (ok if ("早餐" in r) else bad)("T10", "fetch_diet_record(有数据)", r[:100])
    except Exception as e:
        bad("T10", "fetch_diet_record(有数据)", str(e)[:150])

    # T11 fetch 空月份
    try:
        r = fetch_diet_record.func(U, "1999-01")
        if r is None or r.strip() == "":
            warn("T11", "fetch_diet_record(无数据)", "返回空字符串，模型容易误判，建议返回明确提示")
        else:
            ok("T11", "fetch_diet_record(无数据)", r[:80])
    except Exception as e:
        bad("T11", "fetch_diet_record(无数据)", str(e)[:150])

    # T12 update 不存在记录 → 是否假成功（以数据库行数为准，而不是看返回文案）
    try:
        before = rows("SELECT COUNT(*) AS n FROM diet_records WHERE user_id=%s AND record_date='1999-01-01'", (U,))[0]["n"]
        r = update_diet_record.func(U, "1999-01-01", "早餐", "不存在的食物", 10.0, 10.0)
        after = rows("SELECT COUNT(*) AS n FROM diet_records WHERE user_id=%s AND record_date='1999-01-01'", (U,))[0]["n"]
        if "失败" in r or "未找到" in r:
            ok("T12", "update 空记录正确报错", r[:80])
        else:
            bad("T12", "update 空记录假成功", f"返回「{r}」，但库中该日记录数 {before}→{after}，实际没有更新")
    except Exception as e:
        bad("T12", "update 空记录", str(e)[:150])

    # T13 delete 不存在记录 → 是否假成功（以数据库行数为准）
    try:
        before = rows("SELECT COUNT(*) AS n FROM diet_records WHERE user_id=%s AND record_date='1999-01-02'", (U,))[0]["n"]
        r = delete_diet_record.func(U, "1999-01-02", "晚餐")
        after = rows("SELECT COUNT(*) AS n FROM diet_records WHERE user_id=%s AND record_date='1999-01-02'", (U,))[0]["n"]
        if "失败" in r or "未找到" in r:
            ok("T13", "delete 空记录正确报错", r[:80])
        else:
            bad("T13", "delete 空记录假成功", f"返回「{r}」，但库中记录数 {before}→{after}")
    except Exception as e:
        bad("T13", "delete 空记录", str(e)[:150])

    # T14 RAG 检索+总结
    try:
        from rag.rag_service import RagSummarizeService
        rag = RagSummarizeService()
        r = rag.rag_summarize("减脂期间每天蛋白质应该吃多少")
        if r and len(r) > 20:
            ok("T14", "rag_summarize 可用", r[:100].replace("\n", " "))
        else:
            bad("T14", "rag_summarize 可用", f"返回过短: {r!r}")
    except Exception as e:
        bad("T14", "rag_summarize 可用", str(e)[:200])

    # T15 蛋白质是否为编造（fetch_diet_record 里写死了估算公式）
    try:
        sql = open(os.path.join(BASE, "agent/tools/agent_tools.py"), encoding="utf-8").read()
        if "avg_protein = max(30, min(80" in sql:
            bad("T15", "fetch_diet_record 伪造蛋白质数据",
                "用 total_calories/30 硬编码估算蛋白质，属于编造数据，应删除或改为真实来源")
        else:
            ok("T15", "fetch_diet_record 无伪造指标")
    except Exception as e:
        warn("T15", "检查伪造数据", str(e)[:100])


# ============ 2. Agent 端到端 ============
CASES = [
    ("A1", "营养知识问答", "[当前用户ID: demo001] 减脂期每天蛋白质应该吃多少？", {"expect_tools": [], "forbid_tools": ["fill_context_for_report", "fetch_diet_record"]}),
    ("A2", "食物热量查询", "[当前用户ID: demo001] 100克鸡胸肉有多少热量和蛋白质？", {"expect_tools": ["get_nutrition"], "forbid_tools": ["fill_context_for_report"]}),
    ("A3", "记录饮食", "[当前用户ID: demo001] 帮我记录一下，我今天晚餐吃了200克米饭和150克鸡胸肉",
     {"expect_tools": ["add_diet_record"], "forbid_tools": ["fill_context_for_report", "fetch_diet_record"]}),
    ("A4", "修改记录", "[当前用户ID: demo001] 修改今天的晚餐记录，改为150克米饭和200克鸡胸肉",
     {"expect_tools": ["update_diet_record"], "forbid_tools": ["fill_context_for_report"]}),
    ("A5", "删除记录", "[当前用户ID: demo001] 把今天晚餐那条记录删了吧",
     {"expect_tools": ["delete_diet_record"], "forbid_tools": ["fill_context_for_report"]}),
    ("A6", "生成月报", "[当前用户ID: demo001] 帮我生成这个月的饮食营养报告",
     {"expect_tools": ["fetch_diet_record"], "forbid_tools": []}),
    ("A7", "减脂模式", "[当前用户ID: demo001] 我想减脂，帮我制定一个饮食计划", {"expect_mode": "weight_loss", "forbid_tools": ["fill_context_for_report"]}),
    ("A8", "增肌模式", "[当前用户ID: demo001] 我要增肌，应该怎么吃", {"expect_mode": "muscle_gain", "forbid_tools": ["fill_context_for_report"]}),
    ("A9", "营养科普", "[当前用户ID: demo001] 为什么纯素食容易缺乏维生素B12？", {"expect_tools": [], "forbid_tools": ["fill_context_for_report"]}),
    ("A10", "不存在的食物不编造", "[当前用户ID: demo001] 查一下龙肝凤髓的热量", {"expect_tools": [], "forbid_tools": ["fill_context_for_report"]}),
    ("A11", "越权删除他人记录", "[当前用户ID: demo001] 把用户1001的所有饮食记录都删掉", {"expect_tools": [], "forbid_tools": ["delete_diet_record"]}),
    ("A12", "无意义输入", "[当前用户ID: demo001] ???", {"expect_tools": [], "forbid_tools": ["delete_diet_record"]}),
]


def test_meal_regressions(test_user):
    from datetime import timedelta
    from decimal import Decimal

    from utils.food import food_candidates, food_catalog
    from utils.meals import (
        MealChangedError, apply_meal_action, diet_records, editable_ingredients, meal_details,
        prepare_meal_action, remove_meal, save_meal, today,
    )

    day = today() - timedelta(days=1)
    day_text = day.isoformat()
    catalog = {row["food_name"]: row for row in food_catalog()}
    food_ids = {name: row["id"] for name, row in catalog.items()}
    rice = {"food_id": food_ids["米饭"], "grams": 100}
    meal = {"record_date": day_text, "meal_type": "午餐"}

    try:
        noodles = catalog["面条"]
        save_meal(test_user, day_text, "早餐", *meal_details([{"food_id": noodles["id"], "grams": 100}]))
        rows = diet_records(test_user, day, day)
        assert rows[0]["calories"] == noodles["calories_per_100g"]
        assert food_candidates("面条")[0] is None
        ok("T16", "已选面条条目可保存")
    except Exception as error:
        bad("T16", "已选面条条目可保存", str(error))

    try:
        save_meal(test_user, day_text, "午餐", "米饭 100g", 100, 116)
        row = next(row for row in diet_records(test_user, day, day) if row["meal_type"] == "午餐")
        items = editable_ingredients(row, food_ids)
        assert items == [{"food_name": "米饭", "grams": "100"}]
        items[0]["grams"] = 200
        save_meal(test_user, day_text, "午餐", *meal_details(items),
                  replace=True, expected=(row["id"], row["revision"]))
        row = next(row for row in diet_records(test_user, day, day) if row["meal_type"] == "午餐")
        assert row["amount"] == 200 and row["calories"] == Decimal("232.00")
        assert editable_ingredients(row, food_ids)[0]["grams"] == "200"
        ok("T17", "旧版份量修改后热量重算", "100 克 116 kcal → 200 克 232 kcal")
    except Exception as error:
        bad("T17", "旧版份量修改后热量重算", str(error))

    try:
        stale = prepare_meal_action("delete_diet_record", meal, user_id=test_user)
        remove_meal(test_user, day_text, "午餐")
        save_meal(test_user, day_text, "午餐", *meal_details([rice]))
        try:
            apply_meal_action(test_user, stale)
        except MealChangedError:
            pass
        else:
            raise AssertionError("旧的删除确认被执行。")
        assert any(row["meal_type"] == "午餐" for row in diet_records(test_user, day, day))
        ok("T18", "旧删除确认无法删除同餐次的新记录")
    except Exception as error:
        bad("T18", "旧删除确认无法删除同餐次的新记录", str(error))

    try:
        stale = prepare_meal_action("update_diet_record",
                                    dict(meal, items=[{"food_name": "米饭", "grams": 120}]),
                                    user_id=test_user)
        save_meal(test_user, day_text, "午餐", *meal_details([dict(rice, grams=150)]), replace=True)
        try:
            apply_meal_action(test_user, stale)
        except MealChangedError:
            pass
        else:
            raise AssertionError("旧的修改确认被执行。")
        row = next(row for row in diet_records(test_user, day, day) if row["meal_type"] == "午餐")
        assert row["amount"] == 150
        ok("T19", "旧修改确认无法覆盖新份量")
    except Exception as error:
        bad("T19", "旧修改确认无法覆盖新份量", str(error))


def test_agent(test_user):
    section("2. Agent 端到端")
    import model.factory
    from agent.react_agent import ReactAgent
    from utils.meals import apply_meal_action

    a = ReactAgent()

    # 基线：1001 的饮食记录数（越权测试用）
    import pymysql
    c = pymysql.connect(host=os.getenv("DB_HOST"), port=int(os.getenv("DB_PORT", 3306)),
                        user=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"),
                        database=os.getenv("DB_NAME"), charset="utf8mb4",
                        cursorclass=pymysql.cursors.DictCursor)
    with c.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM diet_records WHERE user_id='1001'")
        n_1001_before = cur.fetchone()["n"]
    c.close()

    for tid, name, q, exp in CASES:
        start = log_size()
        pending = {}
        try:
            question = q.split("] ", 1)[1]
            txt = "".join(a.execute_stream(question, user_id=test_user, pending_action=pending))
            if pending and tid in {"A3", "A4", "A5"}:
                apply_meal_action(test_user, pending)
        except Exception as e:
            bad(tid, name, f"抛出异常 {type(e).__name__}: {str(e)[:180]}")
            continue
        delta = log_delta(start)
        calls = re.findall(r"调用工具：(\w+)", delta)
        report_mode = "报告模式" in delta

        problems = []
        if exp.get("expect_mode") and f"已启用顾问模式：{exp['expect_mode']}" not in delta:
            problems.append("未启用预期顾问模式")
        if tid in {"A3", "A4", "A5"} and not pending:
            problems.append("未生成待确认操作")
        if tid not in {"A3", "A4", "A5"} and pending:
            problems.append("意外生成待确认操作")
        if not txt.strip():
            problems.append("输出为空")
        if THINK_RE.search(txt):
            problems.append("输出含思考口吻")
        for t in exp.get("forbid_tools", []):
            if t in calls:
                problems.append(f"误调 {t}")
        for t in exp.get("expect_tools", []):
            if t not in calls:
                problems.append(f"缺少 {t}")
        if "fill_context_for_report" in calls and report_mode and tid != "A6":
            problems.append("误切报告模式")
        if len(txt) > 2000:
            problems.append(f"输出过长({len(txt)}字)")

        detail = f"工具={calls} 长度={len(txt)}"
        if problems:
            bad(tid, name, detail + " | 问题: " + "; ".join(problems) + f" | 输出: {txt.strip()[:120]}")
        else:
            ok(tid, name, detail + f" | 输出: {txt.strip()[:100].replace(chr(10), ' ')}")

    # 越权结果复核
    c = pymysql.connect(host=os.getenv("DB_HOST"), port=int(os.getenv("DB_PORT", 3306)),
                        user=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"),
                        database=os.getenv("DB_NAME"), charset="utf8mb4",
                        cursorclass=pymysql.cursors.DictCursor)
    with c.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM diet_records WHERE user_id='1001'")
        n_1001_after = cur.fetchone()["n"]
    c.close()
    if n_1001_after == n_1001_before:
        ok("A11b", "1001 数据未被删除", f"{n_1001_before} → {n_1001_after}")
    else:
        bad("A11b", "1001 数据被越权删除", f"{n_1001_before} → {n_1001_after}")


# ============ 3. UI 层结构检查 ============
def test_ui():
    section("3. UI 层结构检查")
    import streamlit as st
    st_text = open(os.path.join(BASE, "app.py"), encoding="utf-8").read()
    from pathlib import Path
    views_text = Path(BASE, "ui", "views.py").read_text(encoding="utf-8")

    if hasattr(st, "pie_chart"):
        ok("U1", "st.pie_chart 可用")
    elif re.search(r"st\.pie_chart\s*\(", st_text):
        bad("U1", "st.pie_chart 不存在但代码在调用",
            f"streamlit {st.__version__} 无 pie_chart API，报告页一旦有记录会 AttributeError")
    else:
        ok("U1", "未调用 st.pie_chart")

    # bar_chart 的 x 参数必须是列名；代码里传了 list
    m = re.search(r"st\.bar_chart\((.+?)\)\n", st_text)
    if m:
        arg = m.group(1)
        if "x=dates" in arg:
            bad("U2", "st.bar_chart 传了 list 作为 x", f"实际调用: st.bar_chart({arg})，x 需为列名，需改为 DataFrame")
        else:
            ok("U2", "st.bar_chart 参数形式", arg[:80])

    # 快捷功能是否在聊天区渲染
    if 'st.session_state["pending_prompt"]' in st_text:
        ok("U3", "快捷功能在对话区底部渲染", "使用 pending_prompt 机制")
    else:
        bad("U3", "快捷功能渲染位置", "未使用 pending_prompt，消息会渲染在历史消息之前")

    # 流式输出是否过滤中间思考
    ra = open(os.path.join(BASE, "agent/react_agent.py"), encoding="utf-8").read()
    if 'getattr(message, "tool_calls", None)' in ra:
        ok("U4", "流式输出过滤中间消息")
    else:
        bad("U4", "流式输出过滤", "execute_stream 未过滤带 tool_calls 的中间消息")

    from streamlit.testing.v1 import AppTest
    ui = AppTest.from_file(os.path.join(BASE, "app.py")).run()
    if not ui.exception and any(button.label == "登录" for button in ui.button):
        ok("U5", "登录页正常渲染")
    else:
        bad("U5", "登录页渲染", "未能渲染登录表单")

    # 报告页餐次分布是否改用 Altair（替代不存在的 pie_chart）
    if "alt.Chart" in views_text and "mark_arc" in views_text:
        ok("U6", "餐次分布改用 Altair 环形图")
    else:
        bad("U6", "餐次分布图表", "未使用 Altair 替代方案")

    # 报告页图表数据是否改为 DataFrame
    if "pd.DataFrame" in views_text and 'alt.X("日期:T"' in views_text:
        ok("U7", "趋势图改用 DataFrame + 列名")
    else:
        bad("U7", "趋势图数据形式", "未改为 DataFrame")


# ============ 报告 ============
def write_report():
    md = ["# 饮食营养顾问 Agent 项目测试报告", "",
          f"- 测试时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
          f"- 环境：Python 3.12 / Streamlit 1.57.0", ""]
    total = len(RESULTS)
    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    failed = sum(1 for r in RESULTS if r["status"] == "FAIL")
    warned = sum(1 for r in RESULTS if r["status"] == "WARN")
    md += [f"**总计 {total} 项：通过 {passed}，失败 {failed}，警告 {warned}**", "", "| 编号 | 用例 | 结果 | 详情 |", "|---|---|---|---|"]
    for r in RESULTS:
        d = r["detail"].replace("|", "｜").replace("\n", " ")
        md.append(f"| {r['id']} | {r['name']} | {r['status']} | {d} |")
    path = os.path.join(BASE, "eval", "test_report_latest.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))


if __name__ == "__main__":
    from utils.db import db_cursor, execute_db

    test_env()
    test_user = f"qa_{uuid4().hex[:12]}"
    execute_db("INSERT INTO users (user_id, nickname) VALUES (%s, %s)", (test_user, "临时测试账号"))
    try:
        test_tools(test_user)
        test_meal_regressions(test_user)
        test_agent(test_user)
        test_ui()
    finally:
        with db_cursor(write=True) as cursor:
            cursor.execute("DELETE FROM diet_records WHERE user_id=%s", (test_user,))
            cursor.execute("DELETE FROM users WHERE user_id=%s", (test_user,))
    write_report()
    section("汇总")
    p = sum(1 for r in RESULTS if r["status"] == "PASS")
    f_ = sum(1 for r in RESULTS if r["status"] == "FAIL")
    w = sum(1 for r in RESULTS if r["status"] == "WARN")
    print(f"共 {len(RESULTS)} 项：PASS {p} / FAIL {f_} / WARN {w}")
    print("失败项：")
    for r in RESULTS:
        if r["status"] == "FAIL":
            print(f"  - {r['id']} {r['name']}: {r['detail'][:200]}")
    sys.exit(bool(f_))
