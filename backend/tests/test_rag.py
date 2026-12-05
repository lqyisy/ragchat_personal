"""RAG 编排单元测试：build_context + retrieve（阈值/rerank/降级）。"""
from app.services.rag import Hit, build_context, retrieve


def test_build_context_with_hits():
    hits = [
        Hit(text="片段A的内容", score=0.91, doc_id="a", source="a.txt"),
        Hit(text="片段B的内容", score=0.85, doc_id="b", source="b.txt"),
    ]
    ctx = build_context(hits)
    assert "片段A" in ctx
    assert "片段B" in ctx
    assert "来源" in ctx
    assert "[1]" in ctx and "[2]" in ctx


def test_build_context_empty():
    assert build_context([]) == "（无相关资料）"


def test_hit_to_source():
    h = Hit(text="t", score=0.9, doc_id="abc", source="f.txt")
    s = h.to_source()
    assert s["doc_id"] == "abc"
    assert s["source"] == "f.txt"
    assert s["score"] == 0.9


def test_hit_to_source_uses_rerank_score():
    h = Hit(text="t", score=0.5, doc_id="abc", source="f.txt", rerank_score=0.88)
    assert h.to_source()["score"] == 0.88


def test_rrf_fuses_vector_and_keyword_results():
    from app.services.rag import _rrf_fuse

    vector = [{"text": "A", "doc_id": "d", "source": "a", "score": 0.9}]
    keyword = [{"text": "B", "doc_id": "d", "source": "b", "score": 5.0}]
    fused = _rrf_fuse(vector, keyword, rrf_k=60)
    assert len(fused) == 2
    assert all(item["fusion_score"] > 0 for item in fused)


def test_rrf_merges_same_chunk():
    from app.services.rag import _rrf_fuse

    vector = [{"text": "A", "doc_id": "d", "source": "a", "score": 0.9}]
    keyword = [{"text": "A", "doc_id": "d", "source": "a", "score": 5.0}]
    fused = _rrf_fuse(vector, keyword, rrf_k=60)
    assert len(fused) == 1
    assert fused[0]["fusion_score"] > 1 / 60


def test_retrieve_filters_below_threshold(monkeypatch, mock_milvus):
    """低于阈值的 chunk 应被丢弃。"""
    from app.services import rag
    monkeypatch.setattr(rag.settings, "retrieval_score_threshold", 0.3)
    monkeypatch.setattr(rag.settings, "rerank_enabled", False)
    hits = retrieve("问题")
    # mock_milvus 返回 3 条，其中 0.10 低于阈值 0.3，应被过滤
    assert all(h.score >= 0.3 for h in hits)
    assert len(hits) == 2


def test_retrieve_applies_rerank(monkeypatch, mock_milvus):
    """rerank 启用时，按 rerank 返回的索引重排。"""
    from app.services import rag
    monkeypatch.setattr(rag.settings, "retrieval_score_threshold", 0.0)
    monkeypatch.setattr(rag.settings, "rerank_enabled", True)
    monkeypatch.setattr(rag.settings, "top_k", 2)
    hits = retrieve("问题")
    # mock_rerank 返回倒序索引，重排后第一条应是原 filtered 的最后一条
    assert len(hits) == 2
    assert hits[0].rerank_score is not None


def test_retrieve_degrades_without_rerank(monkeypatch, mock_milvus):
    """rerank_enabled=False 时降级为直接取 top_k。"""
    from app.services import rag
    monkeypatch.setattr(rag.settings, "retrieval_score_threshold", 0.0)
    monkeypatch.setattr(rag.settings, "rerank_enabled", False)
    monkeypatch.setattr(rag.settings, "top_k", 2)
    hits = retrieve("问题")
    assert len(hits) == 2
    assert all(h.rerank_score is None for h in hits)


def test_answer_stream_uses_provided_hits(monkeypatch, mock_milvus):
    """传入 hits 时不应再次 retrieve。"""
    from app.services import rag

    called = {"retrieve": False}

    def spy_retrieve(q):
        called["retrieve"] = True
        return []

    monkeypatch.setattr(rag, "retrieve", spy_retrieve)
    monkeypatch.setattr(rag.llm, "stream_chat", lambda question, context: iter(["ok"]))
    hits = [Hit(text="t", score=0.9, doc_id="a", source="a.txt")]
    list(rag.answer_stream("问题", hits=hits))
    assert not called["retrieve"], "传入 hits 后不应再调 retrieve"
