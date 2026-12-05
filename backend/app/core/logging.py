"""结构化日志配置。

输出 JSON 格式（时间、level、logger、message、request_id），
便于日志系统(ELK/Loki)检索。request_id 由 RequestIDMiddleware 注入 contextvar，
日志 filter 自动取值附加到每条日志。
"""
import logging
import sys
from contextvars import ContextVar

try:
    # python-json-logger >= 3 新路径
    from pythonjsonlogger.json import JsonFormatter
except ImportError:  # pragma: no cover
    from pythonjsonlogger.jsonlogger import JsonFormatter  # type: ignore

# 当前请求的 request_id（中间件写入，日志 filter 读取）
request_id_var: ContextVar[str] = ContextVar("request_id", default="")


class RequestIdFilter(logging.Filter):
    """把 contextvar 里的 request_id 注入到每条日志记录。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get() or "-"
        return True


def setup_logging(level: str = "INFO") -> None:
    """配置根 logger：JSON 输出到 stdout。"""
    handler = logging.StreamHandler(sys.stdout)
    fmt = JsonFormatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s %(request_id)s",
        rename_fields={"asctime": "time", "levelname": "level", "name": "logger"},
        json_ensure_ascii=False,
    )
    handler.setFormatter(fmt)
    handler.addFilter(RequestIdFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    # uvicorn/access 日志也走同一 handler
    for noisy in ("uvicorn", "uvicorn.access"):
        logging.getLogger(noisy).handlers.clear()
        logging.getLogger(noisy).propagate = True


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
