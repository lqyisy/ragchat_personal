"""安全核心：密码哈希与 JWT 令牌签发/校验。

- 密码用 bcrypt 哈希存储，不可逆。
- JWT 用 HS256 对称签名；access token 短命（15min）走业务接口，
  refresh token 长命（7d）仅用于换新 access token。
- 令牌通过 httpOnly Cookie 下发，前端 JS 读不到，防 XSS 盗取。
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from passlib.context import CryptContext

from app.config import settings

# bcrypt 哈希上下文
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ---------- 密码 ----------
def hash_password(password: str) -> str:
    return _pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd_context.verify(plain, hashed)


# ---------- JWT ----------
def _create_token(sub: str, expires_delta: timedelta, token_type: str) -> str:
    """签发一个 JWT。sub 是用户标识，token_type 区分 access/refresh。"""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,          # subject：用户 id（字符串）
        "type": token_type,  # access / refresh，防止混用
        "iat": now,
        "exp": now + expires_delta,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(sub: str) -> str:
    return _create_token(sub, timedelta(minutes=settings.access_token_expire_minutes), "access")


def create_refresh_token(sub: str) -> str:
    return _create_token(sub, timedelta(days=settings.refresh_token_expire_days), "refresh")


def decode_token(token: str, expected_type: str) -> Optional[dict]:
    """解码并校验令牌。类型不符或过期/非法返回 None。"""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        return None
    if payload.get("type") != expected_type:
        return None
    return payload
