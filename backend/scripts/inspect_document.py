"""Inspect document chunks stored in Milvus and Elasticsearch.

Run from backend/:
  python scripts/inspect_document.py --doc-id <16-char-doc-id>
  python scripts/inspect_document.py --list
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

# Allow running this file directly from backend/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from elasticsearch import Elasticsearch
from pymilvus import Collection

from app.config import settings
from app.services.milvus_store import ensure_collection


def inspect_milvus(doc_id: str) -> list[dict]:
    if not re.fullmatch(r"[0-9a-f]{16}", doc_id):
        raise ValueError("doc_id 必须是 16 位小写十六进制字符串")
    collection: Collection = ensure_collection()
    rows = collection.query(
        expr=f'doc_id == "{doc_id}"',
        output_fields=["id", "doc_id", "source", "text"],
        limit=16384,
    )
    return list(rows)


def inspect_elasticsearch(doc_id: str) -> list[dict]:
    client = Elasticsearch(settings.elasticsearch_url, request_timeout=10)
    rows = []
    search_after = None
    while True:
        body = {
            "index": settings.elasticsearch_index,
            "query": {"term": {"doc_id": doc_id}},
            "sort": [{"chunk_index": "asc"}],
            "size": 1000,
        }
        if search_after is not None:
            body["search_after"] = search_after
        response = client.search(**body)
        hits = response["hits"]["hits"]
        rows.extend({"es_id": hit["_id"], **hit["_source"]} for hit in hits)
        if not hits:
            break
        search_after = hits[-1]["sort"]
    return rows


def list_milvus_documents() -> None:
    collection: Collection = ensure_collection()
    rows = list(
        collection.query(
            expr="id >= 0",
            output_fields=["doc_id", "source"],
            limit=16384,
        )
    )
    counts = Counter(row.get("doc_id") for row in rows)
    sources = {row.get("doc_id"): row.get("source", "") for row in rows}
    for doc_id, count in sorted(counts.items()):
        print(f"{doc_id}\t{count} chunks\t{sources.get(doc_id, '')}")


def main() -> None:
    parser = argparse.ArgumentParser(description="探查 Milvus 和 Elasticsearch 中的文档分块")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--doc-id", help="要查看的 16 位 doc_id")
    group.add_argument("--list", action="store_true", help="列出 Milvus 中的文档及分块数量")
    args = parser.parse_args()

    if args.list:
        list_milvus_documents()
        return

    doc_id = args.doc_id
    milvus_rows = inspect_milvus(doc_id)
    es_rows = inspect_elasticsearch(doc_id)

    print(f"doc_id: {doc_id}")
    print(f"Milvus chunks: {len(milvus_rows)}")
    print(f"Elasticsearch chunks: {len(es_rows)}")
    print(f"Difference: {len(milvus_rows) - len(es_rows)}")
    print("\n--- Milvus ---")
    print(json.dumps(milvus_rows, ensure_ascii=False, indent=2, default=str))
    print("\n--- Elasticsearch ---")
    print(json.dumps(es_rows, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
