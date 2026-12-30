"""
模型工厂模块
统一初始化大模型和Embedding模型
"""
import os

import dashscope
from dotenv import load_dotenv
from langchain_community.chat_models.tongyi import ChatTongyi
from langchain_community.embeddings import DashScopeEmbeddings
from utils.config_handler import rag_conf
from utils.path_tool import get_abs_path

# 加载环境变量
load_dotenv(get_abs_path(".env"))
if endpoint := os.getenv("DASHSCOPE_BASE_HTTP_API_URL"):
    dashscope.base_http_api_url = endpoint


def init_chat_model() -> ChatTongyi:
    """初始化对话大模型"""
    return ChatTongyi(model=rag_conf["chat_model_name"])


def init_embed_model() -> DashScopeEmbeddings:
    """初始化Embedding模型"""
    return DashScopeEmbeddings(model=rag_conf["embedding_model_name"])


# 全局单例
chat_model = init_chat_model()
embed_model = init_embed_model()
