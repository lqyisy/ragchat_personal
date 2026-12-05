"""Rerank 服务：调用百炼 gte-rerank，对召回的文档重排。

与纯向量检索的区别：向量检索是"问题与文档的语义相似度"，
rerank 用 cross-encoder 做"问题与文档的实际相关度"，精度更高。
典型用法：向量召回 top 20（高召回、低精度）→ rerank 取 top 4（高精度）。

P2a：云端 API，tenacity 仅重试瞬时错误，业务错误立即抛。
"""
from typing import List, Tuple

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import settings


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type((TimeoutError, ConnectionError)),
    reraise=True,
)
def rerank(query: str, documents: List[str], top_n: int) -> List[Tuple[int, float]]:
    """对 documents 按与 query 的相关度重排。

    Args:
        query: 用户问题
        documents: 召回的文档文本列表
        top_n: 返回前 top_n 条

    Returns:
        [(原始 documents 索引, relevance_score), ...] 按 score 降序。
        原始索引用于回查 hit 的 doc_id/source 等元数据。
    """
    if not documents:
        return []

    from app.services.dashscope_client import get_client

    resp = get_client().rerank.create(
        model=settings.rerank_model,
        query=query,
        documents=documents,
        top_n=min(top_n, len(documents)),
    )
    return [(result.index, result.relevance_score) for result in resp.results]
