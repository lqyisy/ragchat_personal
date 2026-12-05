"""问答路由：SSE 流式返回。

SSE（Server-Sent Events）格式：每条消息以 "data: " 开头，结尾两个换行。
前端用 fetch + ReadableStream 逐字读取。

P2a：检索结果先以 sources 事件下发（前端渲染来源卡片），再流式输出回答正文。
事件类型：
  data: {"sources": [...]}   引用来源（回答开始前）
  data: {"content": "..."}   回答正文增量片段
  data: [DONE]               结束标记
"""
import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.config import settings
from app.core.deps import get_current_user
from app.core.logging import get_logger
from app.core.rate_limit import get_user_key, limiter
from app.models.user import User
from app.schemas.chat import ChatRequest
from app.services import rag

logger = get_logger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


def _sse(payload: dict) -> str:
    """把一个 dict 包成 SSE data 事件。"""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _sse_done() -> str:
    """结束标记。"""
    return "data: [DONE]\n\n"


@router.post("")
@limiter.limit(f"{settings.rate_limit_per_minute}/minute", key_func=get_user_key)
async def chat(
    request: Request,
    req: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    """流式问答接口。返回 text/event-stream。"""
    question = req.question.strip()
    if not question:
        question = "（空问题）"

    def event_stream():
        try:
            # 检索一次（带 rerank），先发来源，再用同一批 hits 生成回答
            hits = rag.retrieve(question)
            yield _sse({"sources": [h.to_source() for h in hits]})
            for chunk in rag.answer_stream(question, hits=hits):
                yield _sse({"content": chunk})
        except Exception:
            # 堆栈进日志（带 request_id），前端只收通用提示，不泄漏内部细节
            logger.exception("RAG 生成失败")
            yield _sse({"content": "\n\n[生成出错，请稍后重试]"})
        yield _sse_done()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # 告诉 nginx 不要缓冲，立即透传
        },
    )
