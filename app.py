from pathlib import Path
from time import monotonic

import streamlit as st
from pymysql import MySQLError

from ui.views import food_page, report_page
from utils.accounts import authenticate, change_password, get_preferences, register, save_preferences, save_profile
from utils.conversations import latest_conversation, list_conversations, load_messages, new_conversation_id, save_exchange
from utils.food import format_number
from utils.logger_handler import logger
from utils.meals import apply_meal_action

ROOT = Path(__file__).resolve().parent
PAGES = ("对话顾问", "食物成分库", "饮食报告")
REPORT_PROMPT = "请为我生成本月饮食营养报告。"

st.set_page_config(
    page_title="饮食营养顾问",
    page_icon="🥗",
    layout="wide",
    initial_sidebar_state="auto",
)
st.html(f"<style>{(ROOT / 'ui/theme.css').read_text(encoding='utf-8')}</style>")


def go_to(page):
    st.session_state["next_page"] = page
    st.rerun()


def request_report():
    st.session_state["pending_prompt"] = REPORT_PROMPT
    go_to(PAGES[0])


def login_page():
    with st.container(key="brandline"):
        st.markdown(":material/nutrition:　**饮食营养顾问**")
    with st.container(key="auth_layout"):
        hero, auth = st.columns([1.25, 1], gap="large", vertical_alignment="center")
    with hero, st.container(key="welcome"):
        st.title("把每一餐记清楚")
        st.write("查食物成分、记下吃过的一餐，再看看这段时间的饮食变化。")
        st.image(str(ROOT / "assets/meal-cover.webp"), width="stretch")
    with auth, st.container(key="auth"):
        st.subheader("进入饮食顾问")
        login_tab, register_tab = st.tabs(["登录", "注册"])
        with login_tab:
            with st.form("login"):
                user_id = st.text_input("用户 ID", max_chars=20, placeholder="输入你的用户 ID")
                password = st.text_input("密码", type="password", placeholder="输入密码")
                submitted = st.form_submit_button("登录", type="primary", width="stretch")
            if submitted:
                if not user_id.strip() or not password:
                    st.error("请输入用户 ID 和密码。")
                else:
                    _sign_in(user_id, password)
        with register_tab:
            with st.form("register", clear_on_submit=False):
                new_id = st.text_input("设置用户 ID", max_chars=20)
                nickname = st.text_input("昵称", max_chars=50)
                new_password = st.text_input("设置密码", type="password")
                confirmation = st.text_input("确认密码", type="password")
                create = st.form_submit_button("创建账号", type="primary", width="stretch")
            if create:
                try:
                    register(new_id, nickname, new_password, confirmation)
                except ValueError as error:
                    st.error(str(error))
                else:
                    _sign_in(new_id, new_password)


def _sign_in(user_id, password):
    user = authenticate(user_id, password)
    if not user:
        st.error("用户 ID 或密码错误。")
        return
    uid = user["user_id"]
    conversation = latest_conversation(uid)
    messages = load_messages(uid, conversation)
    preferences = get_preferences(uid)

    st.session_state.clear()
    st.session_state.update(
        user=user, conversation_id=conversation, messages=messages, preferences=preferences, page=PAGES[0]
    )
    st.rerun()


def sidebar(user):
    user_id = user["user_id"]
    with st.sidebar:
        st.markdown("### 饮食营养顾问")
        st.caption(f"{user['nickname'] or user_id} · {user_id}")
        if st.button("开启新对话", icon=":material/add:", width="stretch", type="primary"):
            _open_conversation(new_conversation_id(), [])

        with st.expander("历史对话", icon=":material/history:"):
            sessions = list_conversations(user_id)
            if not sessions:
                st.caption("你还没有保存的对话。")
            for item in sessions:
                cid = item["id"]
                title = "早期对话" if cid == "legacy" else " ".join(item["title"].split())
                title = title[:23] + ("…" if len(title) > 23 else "")
                if st.button(title, key=f"open_{cid}", width="stretch",
                             disabled=cid == st.session_state["conversation_id"],
                             help=f"{item['updated']:%m-%d %H:%M} · {item['message_count']} 条消息"):
                    _open_conversation(cid, load_messages(user_id, cid))
        with st.expander("我的资料", icon=":material/person:"):
            _profile(user)
        with st.expander("饮食偏好", icon=":material/restaurant:"):
            _preferences(user_id)
        with st.expander("修改密码", icon=":material/lock:"):
            _password(user_id)
        if st.button("退出登录", icon=":material/logout:", width="stretch"):
            st.session_state.clear()
            st.rerun()


def _open_conversation(conversation_id, messages):
    st.session_state.update(conversation_id=conversation_id, messages=messages)
    st.session_state.pop("pending_meal", None)
    st.session_state.pop("pending_prompt", None)
    go_to(PAGES[0])


def _profile(user):
    with st.form("profile"):
        nickname = st.text_input("昵称", value=user["nickname"] or "", max_chars=50)
        age = st.number_input("年龄", min_value=1, max_value=130, value=user["age"], step=1)
        options = [None, "男", "女", "其他"]
        gender = st.selectbox("性别", options, index=options.index(user["gender"]), key="profile_gender",
                              format_func=lambda choice: choice or "暂不填写")
        height = st.number_input("身高（cm）", min_value=20.0, max_value=260.0,
                                 value=float(user["height"]) if user["height"] else None, step=1.0)
        weight = st.number_input("体重（kg）", min_value=2.0, max_value=400.0,
                                 value=float(user["weight"]) if user["weight"] else None, step=1.0)
        save = st.form_submit_button("保存资料", width="stretch")
    if save:
        try:
            st.session_state["user"] = save_profile(user["user_id"], nickname, age, gender, height, weight)
        except ValueError as error:
            st.error(str(error))
        else:
            st.session_state["notice"] = "已保存个人资料。"
            st.rerun()


def _preferences(user_id):
    saved = st.session_state["preferences"]
    with st.form("edit_preferences"):
        taste = st.text_input("口味", value=saved.get("taste_preference") or "", max_chars=100)
        diet = st.text_input("饮食类型", value=saved.get("dietary_type") or "", max_chars=50)
        goal = st.text_input("饮食目标", value=saved.get("health_goal") or "", max_chars=100)
        allergies = st.text_input("过敏原", value=saved.get("allergies") or "", max_chars=200)
        dislikes = st.text_input("忌口", value=saved.get("dislikes") or "", max_chars=200)
        save = st.form_submit_button("保存偏好", width="stretch")
    if save:
        save_preferences(user_id, taste, diet, goal, allergies, dislikes)
        st.session_state["preferences"] = get_preferences(user_id)
        st.session_state["notice"] = "已保存饮食偏好。"
        st.rerun()


def _password(user_id):
    with st.form("password", clear_on_submit=True):
        old = st.text_input("原密码", type="password")
        new = st.text_input("新密码", type="password")
        again = st.text_input("确认新密码", type="password")
        save = st.form_submit_button("更新密码", width="stretch")
    if save:
        try:
            change_password(user_id, old, new, again)
        except ValueError as error:
            st.error(str(error))
        else:
            st.session_state["notice"] = "密码已更新。"
            st.rerun()


@st.cache_resource(show_spinner=False)
def get_agent():
    from agent.react_agent import ReactAgent

    return ReactAgent()


def chat_page(user):
    user_id = user["user_id"]
    with st.container(key="assistant_intro"):
        st.title("今天吃些什么？")
        st.write("查营养、聊搭配，或告诉我吃了什么、哪一餐和各吃了多少克。")
    find_food, view_report, ask_example = st.columns(3)
    if find_food.button("查食物营养", icon=":material/search:", width="stretch"):
        go_to(PAGES[1])
    if view_report.button("记一餐", icon=":material/edit_calendar:", width="stretch"):
        st.session_state["open_add_meal"] = True
        go_to(PAGES[2])
    sample = ask_example.button("问饮食搭配", icon=":material/chat:", width="stretch",
                                 disabled=bool(st.session_state.get("pending_meal")))
    if not st.session_state["messages"]:
        st.caption("试试：帮我记录今天午餐，吃了 200 克米饭和 150 克鸡胸肉。")
    for message in st.session_state["messages"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    pending = st.session_state.get("pending_meal")
    if pending:
        _render_proposal(user_id, pending)

    prompt = st.chat_input("问营养问题，或记录你刚吃的一餐…", max_chars=1200, disabled=bool(pending))
    queued = st.session_state.pop("pending_prompt", None)
    if pending:
        return
    if sample:
        prompt = "有什么简单的工作日午餐搭配建议？"
    question = (queued or prompt or "").strip()
    if question:
        _answer_question(user_id, question)


def _answer_question(user_id, question):
    conversation_id = st.session_state["conversation_id"]
    messages = st.session_state["messages"]
    previous = messages[-8:]
    proposal = {}
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("正在获取回答…"):
            area = st.empty()
            answer = ""
            last_update = 0
            try:
                for part in get_agent().execute_stream(
                    question, user_id=user_id, history=previous, pending_action=proposal
                ):
                    answer += part
                    now = monotonic()
                    if now - last_update >= 0.06:
                        area.markdown(answer + "▌")
                        last_update = now
            except Exception as error:
                logger.warning("顾问回答失败：%s", type(error).__name__)
                area.error("智能顾问暂时无法回答。可以稍后重试，或直接使用食物库和饮食报告。")
                return
            if not answer.strip():
                if proposal:
                    answer = "请在下方核对并确认这条餐次操作。"
                else:
                    area.warning("这次没有收到有效回答，请重试。")
                    return
            area.markdown(answer)

    try:
        save_exchange(user_id, conversation_id, question, answer)
    except MySQLError:
        st.warning("本轮对话暂未保存到数据库。")
    st.session_state["messages"] = [
        *messages, {"role": "user", "content": question}, {"role": "assistant", "content": answer}
    ]
    if proposal:
        st.session_state["pending_meal"] = proposal
    st.rerun()


def _render_proposal(user_id, proposal):
    verb = {
        "add_diet_record": "新增",
        "update_diet_record": "修改",
        "delete_diet_record": "删除",
    }[proposal["action"]]
    with st.container(key="pending_meal"):
        st.subheader(f"确认{verb}饮食记录")
        st.write(f"{proposal['record_date']} · {proposal['meal_type']}")
        if "previous_food" in proposal:
            st.caption(f"当前记录　{proposal['previous_food']}")
        if "food_name" in proposal:
            st.write(f"{proposal['food_name']} · {format_number(proposal['calories'])} kcal")
        confirm, cancel = st.columns(2)
        if confirm.button(f"确认{verb}", type="primary", width="stretch"):
            try:
                st.session_state["notice"] = apply_meal_action(user_id, proposal)
            except ValueError as error:
                st.error(str(error))
            else:
                st.session_state.pop("pending_meal", None)
                st.rerun()
        if cancel.button("取消", width="stretch"):
            st.session_state.pop("pending_meal", None)
            st.rerun()


def main():
    user = st.session_state.get("user")
    if not user:
        login_page()
        return
    if next_page := st.session_state.pop("next_page", None):
        st.session_state["page"] = next_page
    sidebar(user)
    with st.container(key="brandline"):
        st.markdown(":material/nutrition:　**饮食营养顾问**")
    page = st.radio("页面", PAGES, horizontal=True, key="page", label_visibility="collapsed")
    if notice := st.session_state.pop("notice", None):
        st.success(notice)
    if page == PAGES[1]:
        food_page(go_to)
    elif page == PAGES[2]:
        report_page(user["user_id"], request_report)
    else:
        chat_page(user)


try:
    main()
except MySQLError as error:
    logger.warning("页面数据库请求失败（错误代码 %s）", error.args[0] if error.args else "unknown")
    st.error("无法读取数据库。请检查 MySQL 连接，并确认已运行 python sql/upgrade_db.py。")
