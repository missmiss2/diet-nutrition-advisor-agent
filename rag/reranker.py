"""
Reranker重排序模块
使用bge-reranker-base对检索结果进行重排序
"""
from langchain_core.documents import Document
from utils.logger_handler import logger


class Reranker:
    def __init__(self, model_name: str = "BAAI/bge-reranker-base"):
        self.model_name = model_name
        self.reranker = None
        self._load_model()
    
    def _load_model(self):
        try:
            from sentence_transformers import CrossEncoder
            logger.info(f"加载Reranker模型：{self.model_name}")
            self.reranker = CrossEncoder(self.model_name)
            logger.info("Reranker模型加载成功")
        except Exception as e:
            logger.warning(f"Reranker模型加载失败：{e}")
            logger.warning("将降级为不重排序")
            self.reranker = None
    
    def rerank(self, query: str, docs: list[Document], top_k: int = 3) -> list[Document]:
        """
        对检索结果进行重排序
        :param query: 查询语句
        :param docs: 检索到的文档列表
        :param top_k: 返回前k个
        :return: 重排序后的文档列表
        """
        if not self.reranker or not docs:
            return docs[:top_k]
        
        try:
            # 构造输入对
            pairs = [[query, doc.page_content] for doc in docs]
            
            # 计算分数
            scores = self.reranker.predict(pairs)
            
            # 按分数排序
            doc_scores = list(zip(docs, scores))
            doc_scores.sort(key=lambda x: x[1], reverse=True)
            
            # 取top_k
            reranked_docs = [doc for doc, score in doc_scores[:top_k]]
            
            logger.info(f"Rerank完成：{len(docs)} -> {len(reranked_docs)}")
            return reranked_docs
            
        except Exception as e:
            logger.error(f"Rerank失败：{e}")
            return docs[:top_k]
