import re

from langchain.agents.middleware import ModelRequest, dynamic_prompt, wrap_tool_call
from langchain_core.messages import ToolMessage
from pymysql import MySQLError

from agent.tools.agent_tools import MealWriteArguments
from utils.logger_handler import logger
from utils.meals import prepare_meal_action, today
from utils.prompt_loader import PROMPT_MODE_MAP, load_report_prompts, load_system_prompts

REPORT_TERMS = ("报告", "月报", "月度", "这月", "上个月", "整月", "汇总", "营养分析")
WRITE_TERMS = {
    "add_diet_record": re.compile(r"记录|记一下|记下来|记一笔|记上|吃了|喝了"),
    "update_diet_record": re.compile(r"改成|修改|改一下|更正|记错|更新"),
    "delete_diet_record": re.compile(r"删掉|删除|删了|移除|记录.{0,15}不要了"),
}
PERSONAL_TOOLS = {"get_user_id", "get_diet_preference", "fetch_diet_record", *WRITE_TERMS}
MODES = {
    "fill_context_for_report": "report",
    "switch_to_weight_loss_mode": "weight_loss",
    "switch_to_muscle_gain_mode": "muscle_gain",
    "switch_to_nutrition_edu_mode": "nutrition_edu",
}


def _tool_message(request, content):
    return ToolMessage(
        content=content,
        name=request.tool_call["name"],
        tool_call_id=request.tool_call["id"],
    )


@wrap_tool_call
def monitor_tool(request, handler):
    name = request.tool_call["name"]
    args = request.tool_call["args"]
    context = request.runtime.context or {}
    user_id = context.get("user_id")
    question = context.get("question", "")
    wants_report = any(term in question for term in REPORT_TERMS)

    if name in PERSONAL_TOOLS and (not user_id or args.get("user_id") != user_id):
        logger.info("已阻止无有效身份的个人工具请求：%s", name)
        return _tool_message(request, "只能访问当前登录用户自己的记录。")
    if name in {"fill_context_for_report", "fetch_diet_record"} and (not user_id or not wants_report):
        return _tool_message(request, "个人报表需要由已登录的用户明确提出。")

    try:
        if name in WRITE_TERMS:
            pending = context.get("pending_action")
            if pending is None or not WRITE_TERMS[name].search(question):
                return _tool_message(request, "当前请求无法准备这项写入，请继续回答用户的实际问题。")
            if pending:
                return _tool_message(request, "本轮已有一条待确认的餐次操作。")
            if name != "delete_diet_record":
                args = MealWriteArguments.model_validate(args).model_dump()
            pending.update(prepare_meal_action(name, args, user_id=context["user_id"]))
            logger.info("调用工具：%s（生成待确认操作）", name)
            return _tool_message(request, "已在页面生成待确认操作。数据尚未写入，请提示用户核对并确认。")

        logger.info("调用工具：%s", name)
        result = handler(request)
    except ValueError as error:
        return _tool_message(request, str(error))
    except MySQLError:
        logger.warning("工具数据库请求失败：%s", name)
        return _tool_message(request, "数据库暂时不可用，请稍后重试。")

    mode = MODES.get(name)
    if mode:
        active = context.get("active_modes", [])
        if mode == "report":
            active[:] = ["report"]
            logger.info("已启用报告模式")
        elif mode not in active:
            active.append(mode)
    return result


@dynamic_prompt
def prompt_switcher(request: ModelRequest):
    context = request.runtime.context or {}
    active = context.get("active_modes", [])
    if "report" in active:
        prompt = load_report_prompts()
    else:
        prompt = "\n".join([load_system_prompts(), *(PROMPT_MODE_MAP[mode]() for mode in active)])

    user_id = context.get("user_id")
    if user_id:
        prompt += f"\n当前会话的服务端用户 ID 为 {user_id!r}。所有个人工具只能使用这个 ID。"
    prompt += f"\n系统日期是 {today():%Y-%m-%d}（UTC+8）。用户说今天时可直接用这个日期。"
    return prompt
