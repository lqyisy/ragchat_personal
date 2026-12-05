"""认证路由：登录、刷新、登出、当前用户。

令牌通过 httpOnly Cookie 下发：
- access_token：15 分钟，path=/，所有 /api 接口都带。
- refresh_token：7 天，path=/api/auth/refresh，仅刷新接口带（缩小暴露面）。
SameSite=Lax 防 CSRF（同源请求才带 Cookie，跨站表单 POST 不带）。
"""
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.rate_limit import limiter
from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import LoginRequest, MessageResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])

_COOKIE_KW = {
    "httponly": True,
    "samesite": "lax",
    # secure=True 需要 HTTPS，开发期为 http，故默认关闭；生产 HTTPS 环境可置 True
    "secure": False,
}


@router.post("/login", response_model=MessageResponse)
@limiter.limit(f"{settings.login_rate_limit_per_minute}/minute")
def login(
    request: Request,
    body: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """校验账号密码，签发 access + refresh Cookie。"""
    user = db.scalar(select(User).where(User.username == body.username))
    if not user or not verify_password(body.password, user.hashed_password):
        # 用户名/密码错误统一返回相同信息，避免枚举用户
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已停用")

    sub = str(user.id)
    response.set_cookie("access_token", create_access_token(sub), path="/", **_COOKIE_KW)
    response.set_cookie(
        "refresh_token", create_refresh_token(sub), path="/api/auth/refresh", **_COOKIE_KW
    )
    return MessageResponse(message="登录成功")


@router.post("/refresh", response_model=MessageResponse)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    """用 refresh_token 换发新的 access_token。"""
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无刷新令牌")

    payload = decode_token(refresh_token, expected_type="refresh")
    if payload is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="刷新令牌无效或已过期")

    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在或已停用")

    response.set_cookie("access_token", create_access_token(str(user.id)), path="/", **_COOKIE_KW)
    return MessageResponse(message="刷新成功")


@router.post("/logout", response_model=MessageResponse)
def logout(response: Response):
    """清除 Cookie。"""
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/api/auth/refresh")
    return MessageResponse(message="已登出")


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    """返回当前登录用户信息。"""
    return current_user
