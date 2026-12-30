"""
RAG评测脚本
用法：
    python eval/rag_eval.py                    # 基础版评测
    python eval/rag_eval.py --rerank          # 带Rerank的评测
"""
import json
import sys
import os
import argparse

# 添加项目根目录到path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rag.vector_store import VectorStoreService
from rag.rag_service import RagSummarizeService
from utils.logger_handler import logger


def load_testset(testset_path: str) -> list:
    with open(testset_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def calc_keyword_recall(docs: list, expected_keywords: list) -> float:
    """计算关键词召回率：检索到的文档中包含多少期望关键词"""
    if not expected_keywords:
        return 1.0
    
    all_text = " ".join([doc.page_content for doc in docs])
    hit_count = 0
    for kw in expected_keywords:
        if kw in all_text:
            hit_count += 1
    return hit_count / len(expected_keywords)


def calc_answer_accuracy(answer: str, expected_keywords: list) -> float:
    """计算答案关键词命中率：生成的答案里包含多少期望关键词"""
    if not expected_keywords:
        return 1.0
    
    hit_count = 0
    for kw in expected_keywords:
        if kw in answer:
            hit_count += 1
    return hit_count / len(expected_keywords)


def run_eval(use_rerank: bool = False):
    print("=" * 60)
    print(f"开始RAG评测，模式：{'带Rerank' if use_rerank else '基础版'}")
    print("=" * 60)
    
    # 加载测试集
    testset_path = os.path.join(os.path.dirname(__file__), 'testset.json')
    testset = load_testset(testset_path)
    print(f"测试集大小：{len(testset)}条")
    
    # 初始化RAG
    vs = VectorStoreService()
    retriever = vs.get_retriever()
    rag = RagSummarizeService()
    
    # 如果启用rerank，加载reranker
    reranker = None
    if use_rerank:
        try:
            from rag.reranker import Reranker
            reranker = Reranker()
            print("Reranker加载成功")
        except Exception as e:
            print(f"Reranker加载失败：{e}")
            print("降级为基础版评测")
            use_rerank = False
    
    # 逐条评测
    results = []
    total_recall = 0
    total_answer_acc = 0
    
    for i, item in enumerate(testset):
        query = item['query']
        expected_keywords = item['expected_keywords']
        
        # 检索
        docs = retriever.invoke(query)
        
        # Rerank（如果启用）
        if reranker:
            docs = reranker.rerank(query, docs, top_k=3)
        
        # 计算召回率
        recall = calc_keyword_recall(docs, expected_keywords)
        
        # 生成答案
        answer = rag.rag_summarize(query)
        
        # 计算答案准确率
        answer_acc = calc_answer_accuracy(answer, expected_keywords)
        
        results.append({
            'query': query,
            'recall': recall,
            'answer_acc': answer_acc,
            'doc_count': len(docs)
        })
        
        total_recall += recall
        total_answer_acc += answer_acc
        
        print(f"[{i+1}/{len(testset)}] {query}")
        print(f"  召回率: {recall:.2f}, 答案命中率: {answer_acc:.2f}")
    
    # 汇总
    avg_recall = total_recall / len(testset)
    avg_answer_acc = total_answer_acc / len(testset)
    
    print("\n" + "=" * 60)
    print("评测结果汇总")
    print("=" * 60)
    print(f"测试样本数：{len(testset)}")
    print(f"平均关键词召回率：{avg_recall:.4f} ({avg_recall*100:.1f}%)")
    print(f"平均答案关键词命中率：{avg_answer_acc:.4f} ({avg_answer_acc*100:.1f}%)")
    
    # 保存详细结果
    result = {
        'mode': 'rerank' if use_rerank else 'base',
        'total_samples': len(testset),
        'avg_recall': avg_recall,
        'avg_answer_acc': avg_answer_acc,
        'details': results
    }
    
    output_path = os.path.join(os.path.dirname(__file__), f'result_{"rerank" if use_rerank else "base"}.json')
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"\n详细结果已保存到：{output_path}")
    
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--rerank', action='store_true', help='是否启用Rerank')
    args = parser.parse_args()
    
    run_eval(use_rerank=args.rerank)
