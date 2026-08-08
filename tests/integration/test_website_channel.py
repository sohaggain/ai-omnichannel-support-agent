from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.db.models import Base
from src.db.session import get_db
from src.main import app
from src.schemas import AgentReply

# --- Isolated in-memory DB wired into the FastAPI app for this test module ---
engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
Base.metadata.create_all(engine)
TestingSessionLocal = sessionmaker(bind=engine)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db
client = TestClient(app)


def test_website_chat_returns_agent_reply(monkeypatch):
    def fake_handle_customer_message(db, inbound, conversation_url=None):
        assert inbound.channel == "website"
        assert inbound.text == "What is your return policy?"
        return AgentReply(text="You can return items within 30 days.", escalated=False, sources=["faq.md"])

    monkeypatch.setattr("src.channels.website.handle_customer_message", fake_handle_customer_message)

    response = client.post(
        "/channels/website/chat",
        json={"session_id": "sess-1", "message": "What is your return policy?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "You can return items within 30 days."
    assert body["escalated"] is False
    assert body["sources"] == ["faq.md"]


def test_website_chat_rejects_empty_message():
    response = client.post("/channels/website/chat", json={"session_id": "sess-2", "message": ""})
    assert response.status_code == 422


def test_website_chat_rate_limits_after_threshold(monkeypatch):
    def fake_handle_customer_message(db, inbound, conversation_url=None):
        return AgentReply(text="ok", escalated=False)

    monkeypatch.setattr("src.channels.website.handle_customer_message", fake_handle_customer_message)
    monkeypatch.setattr("src.channels.website.inbound_rate_limiter.max_requests", 2)

    session_id = "sess-rate-limit"
    for _ in range(2):
        r = client.post("/channels/website/chat", json={"session_id": session_id, "message": "hi"})
        assert r.status_code == 200

    r = client.post("/channels/website/chat", json={"session_id": session_id, "message": "hi"})
    assert r.status_code == 429
