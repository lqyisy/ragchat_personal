"""RequestID 中间件：为每个请求生成/透传 request_id。

- 读取入站 X-Request-ID 头（无则生成 uuid4）。
- 写入 contextvar，使该请求期间所有日志都带上该 id。
- 在响应头回填 X-Request-ID，便于前端/排错时关联。
"""
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import request_id_var


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = request_id_var.set(rid)
        try:
            response: Response = await call_next(request)
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            request_id_var.reset(token)
