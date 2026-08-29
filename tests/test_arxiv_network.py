"""Network failures must not escape as raw transport exceptions.

arXiv being unreachable is an upstream problem, not a malformed request, so it
must be distinguishable from "that id doesn't exist" — different cause,
different status code, different thing for the user to do about it.
"""
import asyncio

import pytest
from fastapi.testclient import TestClient

import app.arxiv as arxiv
from app.arxiv import ArxivError, ArxivUnavailable, fetch_paper
from app.main import app

UNRESOLVABLE = "https://arxiv-does-not-exist.invalid/api/query"


@pytest.fixture
def unreachable(monkeypatch):
    monkeypatch.setattr(arxiv, "ARXIV_API", UNRESOLVABLE)


def test_transport_failure_raises_arxiv_unavailable(unreachable):
    with pytest.raises(ArxivUnavailable) as e:
        asyncio.run(fetch_paper("1706.03762"))
    msg = str(e.value)
    assert "arXiv" in msg
    assert "connection" in msg.lower() or "reach" in msg.lower()


def test_unavailable_is_an_arxiv_error(unreachable):
    """Callers that only know about ArxivError still catch it."""
    with pytest.raises(ArxivError):
        asyncio.run(fetch_paper("1706.03762"))


def test_route_returns_503_not_500(unreachable):
    """A 500 tells the user nothing. 503 says the upstream is down."""
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/api/extract", json={"arxiv_url": "1706.03762"})
    assert r.status_code == 503, f"got {r.status_code}: {r.text[:120]}"
    assert "arXiv" in r.json()["detail"]


def test_bad_id_is_still_400_not_503():
    """Unreachable upstream and a malformed id must not collapse together."""
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/api/extract", json={"arxiv_url": "https://example.com/nope"})
    assert r.status_code == 400
