import pytest

from app.core.config import settings
from app.core.user import create_user, get_password_hash


@pytest.fixture(autouse=True)
def temp_database(tmp_path, monkeypatch):
    # every test gets its own empty database file; the real app/data is never touched
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))


def test_created_user_can_be_found():
    assert create_user("alice", "hash-1") is True
    assert get_password_hash("alice") == "hash-1"


def test_unknown_user_gives_none():
    assert get_password_hash("nobody") is None


def test_duplicate_username_is_refused_and_keeps_the_first_hash():
    assert create_user("alice", "hash-1") is True
    assert create_user("alice", "hash-2") is False
    assert get_password_hash("alice") == "hash-1"


def test_users_are_kept_apart():
    create_user("alice", "hash-a")
    create_user("bob", "hash-b")
    assert get_password_hash("alice") == "hash-a"
    assert get_password_hash("bob") == "hash-b"


def test_sql_in_a_username_is_just_text():
    create_user("alice", "hash-a")
    assert create_user("x'; DROP TABLE users; --", "hash-x") is True
    # the table is still there and alice is still in it
    assert get_password_hash("alice") == "hash-a"


def test_data_survives_between_calls():
    create_user("alice", "hash-a")
    # get_password_hash opens a fresh connection, so this reads the saved file
    assert get_password_hash("alice") == "hash-a"
