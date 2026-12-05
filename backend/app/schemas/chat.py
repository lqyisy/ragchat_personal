"""问答相关 Pydantic 模型。"""
from pydantic import BaseModel


class ChatRequest(BaseModel):
    question: str


class SourceItem(BaseModel):
    """引用来源条目：随 SSE sources 事件下发给前端。"""
    doc_id: str
    source: str
    score: float
