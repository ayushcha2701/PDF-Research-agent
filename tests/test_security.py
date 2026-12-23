import jwt

from app.core.config import settings
from app.core.security import create_token, decode_token, hash_password, verify_password


def test_correct_password_verifies():
    hashed = hash_password("password123")
    assert verify_password("password123", hashed)


def test_wrong_password_is_rejected():
    hashed = hash_password("password123")
    assert not verify_password("password124", hashed)


def test_hash_is_not_the_password_and_differs_each_time():
    first = hash_password("password123")
    second = hash_password("password123")
    assert first != "password123"
    # a random salt is mixed in, so the same password never gives the same hash twice
    assert first != second
    assert verify_password("password123", first) and verify_password("password123", second)


def test_token_round_trip_gives_back_the_username():
    assert decode_token(create_token("alice")) == "alice"


def test_expired_token_is_rejected():
    assert decode_token(create_token("alice", minutes=-1)) is None


def test_tampered_token_is_rejected():
    token = create_token("alice")
    broken = token[:-3] + ("abc" if not token.endswith("abc") else "xyz")
    assert decode_token(broken) is None


def test_garbage_is_rejected():
    assert decode_token("not.a.token") is None
    assert decode_token("") is None


def test_token_signed_with_another_secret_is_rejected():
    forged = jwt.encode({"sub": "alice"}, "a-different-secret-that-is-long-enough-123456", algorithm="HS256")
    assert decode_token(forged) is None


def test_token_without_a_username_is_rejected():
    # a token with a good signature but no "sub" has no user inside
    token = jwt.encode({"hello": "world"}, settings.jwt_secret, algorithm="HS256")
    assert decode_token(token) is None
