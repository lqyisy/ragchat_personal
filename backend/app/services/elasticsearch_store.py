"""Elasticsearch keyword storage for document chunks."""
from typing import List

from elasticsearch import Elasticsearch

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _client() -> Elasticsearch:
    return Elasticsearch(settings.elasticsearch_url, request_timeout=10)


def ensure_index() -> None:
    """Create the chunk index with IK analyzers when it does not exist."""
    client = _client()
    if client.indices.exists(index=settings.elasticsearch_index):
        return

    client.indices.create(
        index=settings.elasticsearch_index,
        settings={"number_of_shards": 1, "number_of_replicas": 0},
        mappings={
            "properties": {
                "text": {
                    "type": "text",
                    "analyzer": "ik_max_word",
                    "search_analyzer": "ik_smart",
                },
                "doc_id": {"type": "keyword"},
                "source": {"type": "keyword"},
                "chunk_index": {"type": "integer"},
            }
        },
    )
    logger.info("Elasticsearch 索引已创建", extra={"index": settings.elasticsearch_index})


def index_chunks(doc_id: str, chunks: List[str], source: str) -> None:
    """Index all chunks of one document using deterministic document IDs."""
    ensure_index()
    client = _client()
    operations = []
    for chunk_index, text in enumerate(chunks):
        operations.extend(
            [
                {"index": {"_index": settings.elasticsearch_index, "_id": f"{doc_id}:{chunk_index}"}},
                {
                    "doc_id": doc_id,
                    "source": source,
                    "chunk_index": chunk_index,
                    "text": text,
                },
            ]
        )
    if operations:
        client.bulk(operations=operations, refresh="wait_for")


def keyword_search(query: str, top_k: int = None) -> List[dict]:
    """Return keyword hits as text/source/doc_id/score dictionaries."""
    ensure_index()
    client = _client()
    response = client.search(
        index=settings.elasticsearch_index,
        size=top_k or settings.top_k,
        query={"match": {"text": {"query": query, "operator": "or"}}},
    )
    return [
        {
            "text": hit["_source"].get("text", ""),
            "doc_id": hit["_source"].get("doc_id", ""),
            "source": hit["_source"].get("source", ""),
            "chunk_index": hit["_source"].get("chunk_index", 0),
            "score": hit.get("_score", 0.0),
        }
        for hit in response["hits"]["hits"]
    ]


def delete_doc(doc_id: str) -> int:
    """Delete all indexed chunks belonging to a document."""
    ensure_index()
    client = _client()
    response = client.delete_by_query(
        index=settings.elasticsearch_index,
        query={"term": {"doc_id": doc_id}},
        refresh=True,
        conflicts="proceed",
    )
    return int(response.get("deleted", 0))


def ping() -> bool:
    """Check Elasticsearch availability."""
    return _client().ping()
