"""
配置加载模块
统一加载所有YAML配置文件
"""
import yaml
from utils.path_tool import get_abs_path


def load_config(config_name: str, encoding: str = "utf-8") -> dict:
    """
    通用配置加载函数
    :param config_name: 配置文件名（不含路径，如 "rag.yml"）
    """
    config_path = get_abs_path(f"config/{config_name}")
    with open(config_path, "r", encoding=encoding) as f:
        return yaml.load(f, Loader=yaml.FullLoader)


# 统一导出所有配置
rag_conf = load_config("rag.yml")
chroma_conf = load_config("chroma.yml")
prompts_conf = load_config("prompts.yml")
agent_conf = load_config("agent.yml")


if __name__ == '__main__':
    print("rag_conf:", rag_conf)
    print("chroma_conf:", chroma_conf)
