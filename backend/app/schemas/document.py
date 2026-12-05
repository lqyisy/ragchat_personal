"""文档相关 Pydantic 模型。"""
from pydantic import BaseModel


class DocumentInfo(BaseModel):
    doc_id: str
    source: str
    chunks: int


class UploadResponse(BaseModel):
    doc_id: str
    source: str
    chunks: int


class DeleteResponse(BaseModel):
    doc_id: str
    deleted: bool
