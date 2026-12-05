"""用户相关 Pydantic 模型。"""
from datetime import datetime

from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}  # 允许从 ORM 对象构造


class MessageResponse(BaseModel):
    message: str
