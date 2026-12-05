"""数据库引擎与会话工厂。

P0 阶段使用同步 SQLAlchemy（psycopg2 驱动）。
FastAPI 对同步依赖函数会自动放入线程池执行，不阻塞事件循环。
P1 统一 async 化时再迁移到 asyncpg + AsyncSession。
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,  # 连接被断开时自动重连，避免"连接已关闭"错误
    pool_size=5,
    max_overflow=10,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    """所有 ORM 模型的声明式基类。"""
    pass
