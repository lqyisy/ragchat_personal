"""RAG 编排：把检索、重排、prompt 拼接、生成串起来。

P2a 流程：
  问题 → 向量召回 top 20 → 分数阈值过滤 → 云端 rerank → 取 top_k → 拼 context → 流式生成
"""
from dataclasses import dataclass
from typing import Dict, Iterator, List, Optional, Tuple

from app.config import settings
from app.core.logging import get_logger
from app.services import embedding, elasticsearch_store, llm, milvus_store, reranker

logger = get_logger(__name__)


@dataclass
class Hit:
    """一条检索结果。"""
    text: str
    score: float           # 向量检索相似度
    doc_id: str
    source: str
    rerank_score: Optional[float] = None  # rerank 相关度（若启用）
    fusion_score: Optional[float] = None  # RRF 融合分数

    def to_source(self) -> dict:
        """转为下发给前端的来源条目。"""
        return {
            "doc_id": self.doc_id,
            "source": self.source,
            "score": round(
                self.rerank_score
                if self.rerank_score is not None
                else self.fusion_score
                if self.fusion_score is not None
                else self.score,
                4,
            ),
        }


def _hit_key(item: dict) -> Tuple[str, str]:
    return item.get("doc_id", ""), item.get("text", "")


def _rrf_fuse(vector_hits: List[dict], keyword_hits: List[dict], rrf_k: int) -> List[dict]:
    """Fuse two ranked result lists using Reciprocal Rank Fusion."""
    merged: Dict[Tuple[str, str], dict] = {}
    for rank, item in enumerate(vector_hits, start=1):
        key = _hit_key(item)
        target = merged.setdefault(key, {**item, "fusion_score": 0.0})
        target["fusion_score"] += 1.0 / (rrf_k + rank)
        target["score"] = item.get("score", 0.0)
    for rank, item in enumerate(keyword_hits, start=1):
        key = _hit_key(item)
        target = merged.setdefault(key, {**item, "fusion_score": 0.0})
        target["fusion_score"] += 1.0 / (rrf_k + rank)
        if not target.get("text"):
            target.update(item)
    return sorted(merged.values(), key=lambda item: item["fusion_score"], reverse=True)


def retrieve(question: str) -> List[Hit]:
    """问题 → 双路召回 → RRF 融合 → 阈值过滤 → 重排 → top_k。"""
    vec = embedding.embed_one(question)
    recall_n = max(settings.hybrid_recall_top_n, settings.rerank_recall_top_n) if settings.rerank_enabled else settings.hybrid_recall_top_n
    vector_raw = milvus_store.search(vec, top_k=recall_n)

    # 向量分数和 ES BM25 分数不可直接比较，阈值只作用于 Milvus 结果。
    vector_filtered = [r for r in vector_raw if r["score"] >= settings.retrieval_score_threshold]
    keyword_raw = []
    if settings.hybrid_search_enabled:
        try:
            keyword_raw = elasticsearch_store.keyword_search(question, top_k=recall_n)
        except Exception as exc:
            logger.warning("Elasticsearch 检索失败，降级为向量检索", extra={"error": repr(exc)})

    fused = _rrf_fuse(vector_filtered, keyword_raw, settings.rrf_k)
    filtered = [
        Hit(
            text=r["text"],
            score=r.get("score", 0.0),
            doc_id=r.get("doc_id", ""),
            source=r.get("source", ""),
            fusion_score=r.get("fusion_score"),
        )
        for r in fused
    ]

    if not filtered:
        return []

    # 重排：rerank 对 text 打分，按返回索引重排 hits
    if settings.rerank_enabled and len(filtered) >= 2:
        ranked = reranker.rerank(question, [h.text for h in filtered], top_n=settings.top_k)
        result = []
        for idx, rscore in ranked:
            h = filtered[idx]
            h.rerank_score = rscore
            result.append(h)
        return result

    # 降级：直接取 top_k
    return filtered[: settings.top_k]


def build_context(hits: List[Hit]) -> str:
    """把检索结果拼成给模型的资料字符串。"""
    if not hits:
        return "（无相关资料）"
    blocks = []
    for i, h in enumerate(hits, 1):
        blocks.append(f"[{i}] (来源: {h.source})\n{h.text}")
    return "\n\n".join(blocks)


def answer_stream(question: str, hits: Optional[List[Hit]] = None) -> Iterator[str]:
    """完整的 RAG 流式回答：检索 → 拼 prompt → 流式生成。

    hits: 若调用方已 retrieve 过，传入避免双重检索（如 chat 路径要先拿 sources）。
    """
    if hits is None:
        hits = retrieve(question)
    context = build_context(hits)
    yield from llm.stream_chat(question, context)
