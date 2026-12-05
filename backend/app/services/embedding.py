"""Embedding 服务：调用百炼 text-embedding-v3，把文本转成向量。

P1 改动：
- 不再每次调用设 dashscope.api_key（启动时统一设一次，消除竞态）。
- 单批次调用加 tenacity 指数退避重试（仅瞬时错误）。
- 函数保持同步签名：在 async 端点里用 run_in_threadpool 调用，
  在 SSE 同步生成器里直接调用（Starlette 已线程池化）。
"""
from typing import List

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import settings


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type((TimeoutError, ConnectionError)),
    reraise=True,
)
def _embed_batch(model: str, batch: List[str], dim: int):
    """调用一次 DashScope TextEmbedding（单批最多 25 条）。

    业务错误（status!=200，如 Key 无效/额度耗尽）直接抛 RuntimeError，不重试。
    仅 TimeoutError / ConnectionError 触发重试。
    """
    from app.services.dashscope_client import get_client

    resp = get_client().embeddings.create(model=model, input=batch, dimension=dim)
    return [item.embedding for item in resp.embeddings]


def embed(texts: List[str]) -> List[List[float]]:
    """批量把文本转向量。

    百炼单次请求最多 25 条文本，这里自动分批。
    """
    if not texts:
        return []

    all_vectors: List[List[float]] = []
    batch_size = 25
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        all_vectors.extend(_embed_batch(settings.embed_model, batch, settings.embed_dim))
    return all_vectors


def embed_one(text: str) -> List[float]:
    """单条文本转向量。"""
    return embed([text])[0]
