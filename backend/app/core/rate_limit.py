"""限流：基于 slowapi。

P0 用内存后端，单 worker 够用。P4 多 worker 时切换 Redis 后端。
登录接口按 IP 限流防爆破；业务接口按用户限流。
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

# get_remote_address 取客户端 IP 作为限流 key
# config_filename 指向一个不存在的文件：阻止 slowapi 自行读取项目 .env。
# 原因：slowapi 底层 starlette.Config 在 Windows 下用 gbk 解码含中文注释的 .env 会抛
# UnicodeDecodeError；且配置已由 pydantic-settings 统一管理，无需 slowapi 再读一遍。
limiter = Limiter(key_func=get_remote_address, config_filename=".env.nonexistent-do-not-read")


def get_user_key(request) -> str:
    """按当前登录用户 id 限流；取不到则退化为 IP。"""
    user = getattr(request.state, "user", None)
    if user is not None and getattr(user, "id", None) is not None:
        return f"user:{user.id}"
    return f"ip:{get_remote_address(request)}"
