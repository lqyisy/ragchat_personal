"""FastAPI 应用入口。

P0：认证 / 限流 / 上传加固 / CORS 收敛。
P1：结构化日志 + request_id 中间件；启动设一次 dashscope.api_key；Milvus 优雅断开。
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.core.logging import get_logger, setup_logging
from app.core.rate_limit import limiter
from app.middleware.request_id import RequestIDMiddleware
from app.routers import auth, chat, documents

logger = get_logger(__name__)


def _seed_admin(db_session_factory) -> None:
    """用户表为空且配置了初始管理员凭据时，种子一个 admin。"""
    from sqlalchemy import func, select

    from app.core.security import hash_password
    from app.models.user import User

    if not (settings.initial_admin_username and settings.initial_admin_password):
        return

    with db_session_factory() as db:
        if db.scalar(select(func.count()).select_from(User)) > 0:
            return  # 已有用户，不重复种子
        admin = User(
            username=settings.initial_admin_username,
            hashed_password=hash_password(settings.initial_admin_password),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        logger.info("已种子管理员账号", extra={"admin_user": settings.initial_admin_username})


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---- 启动 ----
    # 0) 日志先于一切
    setup_logging()

    # 1) Milvus 集合
    try:
        from app.services import milvus_store
        milvus_store.ensure_collection()
        logger.info("Milvus 集合已就绪")
    except Exception as e:
        logger.warning("Milvus 连接失败（稍后可重连）", extra={"error": repr(e)})

    # 2) Elasticsearch keyword index
    try:
        from app.services import elasticsearch_store
        elasticsearch_store.ensure_index()
        logger.info("Elasticsearch 索引已就绪")
    except Exception as e:
        logger.warning("Elasticsearch 连接失败（稍后可重试）", extra={"error": repr(e)})

    # 3) 数据库建表 + 种子管理员
    try:
        from app.db.base import Base, SessionLocal, engine
        import app.models.user  # noqa: F401  确保模型被 Base.metadata 发现
        Base.metadata.create_all(bind=engine)
        _seed_admin(SessionLocal)
        logger.info("数据库表已就绪")
    except Exception as e:
        logger.error("数据库初始化失败", extra={"error": repr(e)})

    yield

    # ---- 关闭：优雅断开 Milvus ----
    try:
        from pymilvus import connections
        if connections.has_connection("default"):
            connections.disconnect("default")
            logger.info("Milvus 连接已断开")
    except Exception as e:
        logger.warning("断开 Milvus 失败", extra={"error": repr(e)})


app = FastAPI(
    title="轻量级 RAG 问答系统",
    description="FastAPI + Milvus + 百炼（DashScope）",
    version="0.3.0",
    lifespan=lifespan,
)

# 限流：slowapi 需要把 limiter 挂到 app.state，并注册异常处理器
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):  # noqa: ARG001
    """兜底异常处理：不向前端泄漏堆栈，统一返回 500，堆栈进日志。

    exc 不直接使用：logger.exception() 会自动附加当前异常堆栈。
    保留 exc 参数是因为 FastAPI 异常处理器签名要求。
    """
    logger.exception("未处理异常", extra={"path": request.url.path, "method": request.method})
    return JSONResponse(status_code=500, content={"detail": "服务器内部错误"})


# 中间件顺序（外→内）：RequestID 最外层，确保所有日志（含 CORS/限流）都带 request_id
app.add_middleware(RequestIDMiddleware)
# 开发期 CORS：允许 Vite dev server (5173) 跨域访问。
# 部署期前后端同源走 nginx，这段配置无副作用可保留。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "PUT", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(chat.router)


@app.get("/api/health")
async def health():
    """健康检查，docker compose 用。保持公开。"""
    return {"status": "ok"}
