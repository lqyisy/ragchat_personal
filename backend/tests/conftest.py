"""pytest 共享 fixtures。

策略：
- DB 用 SQLite 临时库（不依赖 Postgres），通过环境变量在 import app 之前覆盖 DATABASE_URL。
- DashScope / Milvus 全部 mock，避免真实网络与计费。
- client fixture 启动 app（lifespan 会建表+种子 admin）。
"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

# 在导入 app 之前固定测试环境
os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")
os.environ.setdefault("INITIAL_ADMIN_USERNAME", "admin")
os.environ.setdefault("INITIAL_ADMIN_PASSWORD", "changeme123")
os.environ.setdefault("DASHSCOPE_API_KEY", "test-key")

# 让 backend/ 在 sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def app():
    """构造 FastAPI app（lifespan 建表+种子 admin）。"""
    from app.main import app as _app
    yield _app
    # session 结束释放引擎连接，消除 SQLite ResourceWarning
    from app.db.base import engine
    engine.dispose()


@pytest.fixture(scope="function")
def client(app):
    """每个测试一个 TestClient（带 lifespan 启动/关闭）。"""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth_client(client):
    """已登录的 client（admin）。"""
    r = client.post("/api/auth/login", json={"username": "admin", "password": "changeme123"})
    assert r.status_code == 200, f"登录失败: {r.status_code} {r.text}"
    return client


@pytest.fixture(autouse=True)
def disable_rate_limit(app):
    """测试内禁用限流：避免 slowapi 内存计数器跨用例累积导致 429 误判。"""
    from app.core.rate_limit import limiter
    limiter.reset()  # 清空计数
    app.state.limiter._enabled = False
    yield
    app.state.limiter._enabled = True


# ---------- DashScope mock ----------
def _fake_embedding_response(vectors):
    """构造一个像 dashscope TextEmbedding 响应的对象。"""
    return SimpleNamespace(
        status_code=200,
        output={"embeddings": [{"embedding": v} for v in vectors]},
    )


def _fake_stream_responses(deltas):
    """构造一个可迭代的流式 LLM 响应序列。"""
    return [
        SimpleNamespace(
            status_code=200,
            output={"choices": [SimpleNamespace(message=SimpleNamespace(content=d))]},
        )
        for d in deltas
    ]


@pytest.fixture(autouse=True)
def mock_dashscope(monkeypatch):
    """自动 mock DashScope embedding / LLM / Rerank，避免真实调用。"""
    def fake_embed_call(model, input, dimension):
        # 每条文本返回一个固定向量（长度=dimension）
        return _fake_embedding_response([[0.1] * dimension for _ in input])

    def fake_generation_call(model, messages, result_format, stream, incremental_output):
        return _fake_stream_responses(["这是", "一个", "测试回答"])

    def fake_rerank_call(model, query, documents, return_documents=None, top_n=None):
        # 返回倒序索引（mock 重排：把后面的提到前面），按 relevance_score 降序
        n = min(top_n or len(documents), len(documents))
        results = [
            SimpleNamespace(index=len(documents) - 1 - i, relevance_score=0.9 - i * 0.1)
            for i in range(n)
        ]
        return SimpleNamespace(status_code=200, output=SimpleNamespace(results=results))

    monkeypatch.setattr("dashscope.TextEmbedding.call", fake_embed_call, raising=False)
    monkeypatch.setattr("dashscope.Generation.call", fake_generation_call, raising=False)
    monkeypatch.setattr("dashscope.TextReRank.call", fake_rerank_call, raising=False)

    fake_client = SimpleNamespace(
        embeddings=SimpleNamespace(
            create=lambda model, input, dimension: SimpleNamespace(
                embeddings=[SimpleNamespace(embedding=v) for v in [[0.1] * dimension for _ in input]]
            )
        ),
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(text_stream=iter(["这是", "一个", "测试回答"]))
            )
        ),
        rerank=SimpleNamespace(
            create=lambda model, query, documents, top_n: SimpleNamespace(
                results=[
                    SimpleNamespace(index=len(documents) - 1 - i, relevance_score=0.9 - i * 0.1)
                    for i in range(min(top_n, len(documents)))
                ]
            )
        ),
    )
    monkeypatch.setattr("app.services.dashscope_client.get_client", lambda: fake_client)


@pytest.fixture(autouse=True)
def mock_elasticsearch(monkeypatch):
    """Mock Elasticsearch IO so tests do not depend on a running ES container."""
    indexed = []
    deleted = []

    monkeypatch.setattr("app.services.elasticsearch_store.ensure_index", lambda: None)
    monkeypatch.setattr(
        "app.services.elasticsearch_store.keyword_search",
        lambda query, top_k=None: [
            {"text": "示例文档片段内容A", "score": 3.0, "doc_id": "0123456789abcdef", "source": "a.txt", "chunk_index": 0},
            {"text": "示例文档片段内容B", "score": 2.0, "doc_id": "0123456789abcdef", "source": "a.txt", "chunk_index": 1},
        ],
    )
    monkeypatch.setattr(
        "app.services.elasticsearch_store.index_chunks",
        lambda doc_id, chunks, source: indexed.append((doc_id, chunks, source)),
    )
    monkeypatch.setattr(
        "app.services.elasticsearch_store.delete_doc",
        lambda doc_id: deleted.append(doc_id) or 1,
    )
    return {"indexed": indexed, "deleted": deleted}


# ---------- Milvus mock ----------
@pytest.fixture
def mock_milvus(monkeypatch):
    """mock milvus_store 的所有 IO 操作。返回 (insert_id, search_hits)。"""
    inserted = []

    def fake_insert(chunks, vectors, source):
        doc_id = "0123456789abcdef"
        inserted.append({"doc_id": doc_id, "source": source, "chunks": len(chunks)})
        return doc_id

    def fake_search(query_vector, top_k=None):
        # P2a: search 返回 dict 结构（text/score/doc_id/source）
        return [
            {"text": "示例文档片段内容A", "score": 0.95, "doc_id": "0123456789abcdef", "source": "a.txt"},
            {"text": "示例文档片段内容B", "score": 0.85, "doc_id": "0123456789abcdef", "source": "a.txt"},
            {"text": "低相关片段", "score": 0.10, "doc_id": "fedcba9876543210", "source": "b.txt"},
        ]

    def fake_list_docs():
        return [{"doc_id": "0123456789abcdef", "source": "a.txt", "chunks": 3}]

    def fake_delete_doc(doc_id):
        from app.services.milvus_store import _is_valid_doc_id
        if not _is_valid_doc_id(doc_id):
            raise ValueError(f"非法 doc_id: {doc_id!r}")
        return 3

    monkeypatch.setattr("app.services.milvus_store.insert", fake_insert)
    monkeypatch.setattr("app.services.milvus_store.search", fake_search)
    monkeypatch.setattr("app.services.milvus_store.list_docs", fake_list_docs)
    monkeypatch.setattr("app.services.milvus_store.delete_doc", fake_delete_doc)
    monkeypatch.setattr("app.services.milvus_store.ensure_collection", lambda: MagicMock())
    return inserted
