from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app.api as api
from app.core.config import settings
from app.core.security import create_token


class FakeAgent:
    """Stands in for ResearchAgent: no Gemini, no MCP."""

    def __init__(self, llm=None, mcp=None):
        self.retrieved = set()

    async def run(self, message):
        reply = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="fake answer"))])
        return reply, []


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))      # empty user database
    monkeypatch.setattr(api, "ResearchAgent", FakeAgent)
    api.app.state.llm = None
    api.app.state.mcp = None
    api.app.state.agents = {}
    # no "with" block, so the lifespan (MCP and Gemini) is not started
    return TestClient(api.app)


def register(client, username="alice", password="password123"):
    return client.post("/register", json={"username": username, "password": password})


def login(client, username="alice", password="password123"):
    return client.post("/login", data={"username": username, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_health_is_public(client):
    assert client.get("/health").status_code == 200


def test_chat_without_a_token_is_refused(client):
    assert client.post("/chat", json={"message": "hi"}).status_code == 401


def test_chat_with_a_garbage_token_is_refused(client):
    response = client.post("/chat", json={"message": "hi"}, headers=bearer("abc"))
    assert response.status_code == 401


def test_chat_with_an_expired_token_is_refused(client):
    token = create_token("alice", minutes=-1)
    assert client.post("/chat", json={"message": "hi"}, headers=bearer(token)).status_code == 401


def test_register_creates_the_user(client):
    assert register(client).status_code == 201


def test_register_rejects_short_username_and_password(client):
    assert register(client, username="al").status_code == 422
    assert register(client, password="short").status_code == 422


def test_register_refuses_a_taken_name_whatever_the_case(client):
    register(client, username="alice")
    assert register(client, username="alice").status_code == 409
    assert register(client, username=" ALICE ").status_code == 409


def test_login_with_the_right_password_gives_a_token(client):
    register(client)
    response = login(client)
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_ignores_case_and_spaces_in_the_username(client):
    register(client, username="alice")
    assert login(client, username=" Alice ").status_code == 200


def test_wrong_password_and_unknown_user_look_the_same(client):
    register(client)
    wrong = login(client, password="not-the-password")
    unknown = login(client, username="bob")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_chat_works_with_a_token_from_login(client):
    register(client)
    token = login(client).json()["access_token"]
    response = client.post("/chat", json={"message": "hello"}, headers=bearer(token))
    assert response.status_code == 200
    assert response.json()["answer"] == "fake answer"


def test_each_user_gets_their_own_agent(client):
    for name in ("alice", "bob"):
        register(client, username=name)
        token = login(client, username=name).json()["access_token"]
        client.post("/chat", json={"message": "hello"}, headers=bearer(token))
    assert set(api.app.state.agents) == {"alice", "bob"}
    assert api.app.state.agents["alice"] is not api.app.state.agents["bob"]


def test_same_user_keeps_the_same_agent(client):
    register(client)
    token = login(client).json()["access_token"]
    client.post("/chat", json={"message": "one"}, headers=bearer(token))
    first = api.app.state.agents["alice"]
    client.post("/chat", json={"message": "two"}, headers=bearer(token))
    assert api.app.state.agents["alice"] is first
