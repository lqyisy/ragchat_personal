"""Milvus 存储服务：建集合、插入、检索。

使用 pymilvus 的 ORM 接口。集合 schema：
  id      自增主键
  vector  1024 维 FLOAT_VECTOR
  text    原文片段
  doc_id  所属文档 id（字符串）
  source  文档来源文件名
索引：IVF_FLAT + COSINE 距离。

P1 改动：移除裸 _connected flag，改用 connections.has_connection 判断；
操作时捕获连接异常并尝试重连一次后重试，避免连接掉线后永不恢复。
"""
import re
import uuid
from typing import Callable, List, TypeVar

from pymilvus import (
    Collection,
    CollectionSchema,
    DataType,
    FieldSchema,
    connections,
    utility,
)

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


def _connect() -> None:
    """连接 Milvus：未连才连，已连直接返回。"""
    if connections.has_connection("default"):
        return
    connections.connect(
        alias="default",
        host=settings.milvus_host,
        port=str(settings.milvus_port),
    )


def _with_reconnect(fn: Callable[[], T]) -> T:
    """执行一次 Milvus 操作，连接异常时重连一次后重试。"""
    _connect()
    try:
        return fn()
    except Exception as e:
        # 连接类异常：尝试断开重连一次
        logger.warning(f"Milvus 操作失败，尝试重连: {e!r}")
        try:
            connections.disconnect("default")
        except Exception:
            pass
        _connect()
        return fn()  # 重试一次，再失败由调用方处理


def ensure_collection() -> Collection:
    """确保集合存在，不存在则创建并加载。返回 Collection 对象。"""
    def _ensure():
        name = settings.collection_name

        if utility.has_collection(name):
            col = Collection(name)
        else:
            fields = [
                FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
                FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=settings.embed_dim),
                FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=8192),
                FieldSchema(name="doc_id", dtype=DataType.VARCHAR, max_length=64),
                FieldSchema(name="source", dtype=DataType.VARCHAR, max_length=512),
            ]
            schema = CollectionSchema(fields, description="RAG document chunks")
            col = Collection(name, schema)

            # 建索引（IVF_FLAT + COSINE）
            col.create_index(
                field_name="vector",
                index_params={
                    "index_type": "IVF_FLAT",
                    "metric_type": "COSINE",
                    "params": {"nlist": 128},
                },
            )

        col.load()
        return col

    return _with_reconnect(_ensure)


def insert(chunks: List[str], vectors: List[List[float]], source: str) -> str:
    """插入一批分块。返回生成的 doc_id。"""
    def _insert():
        col = ensure_collection()
        doc_id = uuid.uuid4().hex[:16]
        col.insert(
            [
                vectors,                          # vector
                chunks,                           # text
                [doc_id] * len(chunks),           # doc_id
                [source] * len(chunks),           # source
            ]
        )
        col.flush()
        return doc_id

    return _with_reconnect(_insert)


def search(query_vector: List[float], top_k: int = None) -> List[dict]:
    """检索 top_k 个最相似分块。

    返回 [{"text","score","doc_id","source"}, ...]，按相似度降序。
    P2a：扩展返回 doc_id/source 用于引用溯源。
    """
    def _search():
        col = ensure_collection()
        tk = top_k or settings.top_k
        results = col.search(
            data=[query_vector],
            anns_field="vector",
            param={"metric_type": "COSINE", "params": {"nprobe": 10}},
            limit=tk,
            output_fields=["text", "doc_id", "source"],
        )
        hits = results[0]
        # pymilvus 2.5 中 hits 是 SequenceIterator，不能直接 for 循环，
        # 要先转成 list（这也会触发数据实际拉取）。
        hits = list(hits)
        return [
            {
                "text": hit.entity.get("text"),
                "score": hit.score,
                "doc_id": hit.entity.get("doc_id"),
                "source": hit.entity.get("source"),
            }
            for hit in hits
        ]

    return _with_reconnect(_search)


def list_docs() -> List[dict]:
    """列出所有已入库文档（按 doc_id 去重统计分块数）。"""
    def _list():
        col = ensure_collection()
        col.load()
        res = col.query(
            expr="id >= 0",
            output_fields=["doc_id", "source"],
            limit=16384,
        )
        # query 在某些 pymilvus 版本也返回迭代器，统一转 list
        res = list(res)
        seen: dict[str, dict] = {}
        for row in res:
            did = row.get("doc_id")
            if did in seen:
                seen[did]["chunks"] += 1
            else:
                seen[did] = {"doc_id": did, "source": row.get("source", ""), "chunks": 1}
        return list(seen.values())

    return _with_reconnect(_list)


def delete_doc(doc_id: str) -> int:
    """删除某文档的所有分块，返回删除条数。

    doc_id 必须为 16 位十六进制（insert 时 uuid.uuid4().hex[:16] 生成），
    严格校验后再拼表达式，避免 Milvus 表达式注入。
    """
    if not _is_valid_doc_id(doc_id):
        raise ValueError(f"非法 doc_id: {doc_id!r}")  # 由路由层转 400

    def _delete():
        col = ensure_collection()
        res = col.delete(expr=f'doc_id == "{doc_id}"')
        col.flush()
        # pymilvus delete 返回 MutationResult，其 delete_count 在部分版本可用，
        # 兜底为 1 表示已执行删除（精确计数 P3 由元数据库保证）。
        return getattr(res, "delete_count", None) or 1

    return _with_reconnect(_delete)


_DOC_ID_RE = re.compile(r"^[0-9a-f]{16}$")


def _is_valid_doc_id(doc_id: str) -> bool:
    return isinstance(doc_id, str) and bool(_DOC_ID_RE.match(doc_id))
