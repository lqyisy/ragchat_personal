"""安全核心单元测试：密码哈希 + JWT 签发/校验/类型隔离。"""
from app.core import security as sec


def test_password_hash_and_verify():
    h = sec.hash_password("s3cret")
    assert h != "s3cret"
    assert sec.verify_password("s3cret", h)
    assert not sec.verify_password("wrong", h)


def test_access_token_roundtrip():
    token = sec.create_access_token("42")
    payload = sec.decode_token(token, expected_type="access")
    assert payload is not None
    assert payload["sub"] == "42"
    assert payload["type"] == "access"


def test_refresh_token_roundtrip():
    token = sec.create_refresh_token("42")
    payload = sec.decode_token(token, expected_type="refresh")
    assert payload is not None
    assert payload["sub"] == "42"


def test_token_type_isolation():
    """access token 不能当 refresh 用，反之亦然。"""
    access = sec.create_access_token("42")
    refresh = sec.create_refresh_token("42")
    assert sec.decode_token(access, expected_type="refresh") is None
    assert sec.decode_token(refresh, expected_type="access") is None


def test_invalid_token_returns_none():
    assert sec.decode_token("garbage", expected_type="access") is None
    assert sec.decode_token("", expected_type="access") is None
