from utils.config_handler import prompts_conf
from utils.path_tool import get_abs_path
from utils.logger_handler import logger


def load_prompt_by_key(prompt_key: str) -> str:
    """通用提示词加载函数，根据配置key加载"""
    try:
        prompt_path = get_abs_path(prompts_conf[prompt_key])
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read()
    except KeyError as e:
        logger.error(f"[load_prompt_by_key] 在yaml配置项中没有 {prompt_key} 配置项")
        raise e
    except Exception as e:
        logger.error(f"[load_prompt_by_key] 解析提示词出错：{str(e)}")
        raise e


# 兼容原有函数
def load_system_prompts():
    return load_prompt_by_key("main_prompt_path")


def load_rag_prompts():
    return load_prompt_by_key("rag_summarize_prompt_path")


def load_report_prompts():
    return load_prompt_by_key("report_prompt_path")


def load_weight_loss_prompts():
    return load_prompt_by_key("weight_loss_prompt_path")


def load_muscle_gain_prompts():
    return load_prompt_by_key("muscle_gain_prompt_path")


def load_nutrition_edu_prompts():
    return load_prompt_by_key("nutrition_edu_prompt_path")


# 模式映射表
PROMPT_MODE_MAP = {
    "normal": load_system_prompts,
    "report": load_report_prompts,
    "weight_loss": load_weight_loss_prompts,
    "muscle_gain": load_muscle_gain_prompts,
    "nutrition_edu": load_nutrition_edu_prompts,
}


if __name__ == '__main__':
    for mode, loader in PROMPT_MODE_MAP.items():
        print(f"{mode}: {len(loader())} 字符")
