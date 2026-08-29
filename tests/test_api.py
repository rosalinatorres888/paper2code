"""API-shape tests. No network, no API key spend."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app
from app.schema import ExtractRequest


def _fake_settings() -> Settings:
    return Settings(anthropic_api_key="sk-ant-api03-" + "x" * 80,
                    allowed_origins="http://localhost:8000")


app.dependency_overrides[get_settings] = _fake_settings
client = TestClient(app)


def test_health_reports_status_without_leaking_the_key():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["key_configured"] is True
    # the key itself must never appear in any response
    assert "sk-ant" not in r.text


def test_rejects_both_inputs():
    r = client.post("/api/extract", json={"arxiv_url": "1706.03762",
                                          "raw_text": "x" * 200})
    assert r.status_code == 422


def test_rejects_neither_input():
    assert client.post("/api/extract", json={}).status_code == 422


def test_rejects_unparseable_arxiv_id_before_spending_tokens():
    r = client.post("/api/extract", json={"arxiv_url": "https://example.com/nope"})
    assert r.status_code == 400
    assert "arXiv id" in r.json()["detail"]


def test_rejects_unknown_framework():
    r = client.post("/api/extract", json={"arxiv_url": "1706.03762",
                                          "framework": "tensorflow"})
    assert r.status_code == 422


def test_short_pasted_text_is_rejected():
    with pytest.raises(Exception):
        ExtractRequest(raw_text="too short")
