"""Shared DashScope 2.x client factory."""
from dashscope import Client

from app.config import settings


def get_client() -> Client:
    kwargs = {
        "api_key": settings.dashscope_api_key,
        "region": settings.dashscope_region,
        "timeout": 60,
        "max_retries": 0,
    }
    if settings.dashscope_base_url:
        kwargs["base_url"] = settings.dashscope_base_url
    if settings.dashscope_workspace:
        kwargs["workspace"] = settings.dashscope_workspace
    if settings.dashscope_protocol:
        kwargs["protocol"] = settings.dashscope_protocol
    return Client(**kwargs)
