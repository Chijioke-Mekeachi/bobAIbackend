import httpx
import pytest

import app.main as main
from app.schemas.web_search import WebSearchRequest


async def healthy_check():
    return None


@pytest.mark.asyncio
async def test_health_reports_dependency_status(monkeypatch):
    settings = main.get_settings()
    monkeypatch.setattr(settings, "upstream_jwks_url", None)
    monkeypatch.setattr(main, "_check_mongodb", healthy_check)
    monkeypatch.setattr(main, "_check_openai", healthy_check)
    monkeypatch.setattr(main, "_check_web_search", healthy_check)

    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "checks": {
            "mongodb": "ok",
            "openai": "ok",
            "web_search": "ok",
            "upstream_jwks": "not_used",
        },
    }


@pytest.mark.asyncio
async def test_health_returns_503_when_a_dependency_is_unavailable(monkeypatch):
    async def unavailable():
        raise RuntimeError("private diagnostic detail")

    monkeypatch.setattr(main.get_settings(), "upstream_jwks_url", None)
    monkeypatch.setattr(main, "_check_mongodb", unavailable)
    monkeypatch.setattr(main, "_check_openai", healthy_check)
    monkeypatch.setattr(main, "_check_web_search", healthy_check)

    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "checks": {
            "mongodb": "error",
            "openai": "ok",
            "web_search": "ok",
            "upstream_jwks": "not_used",
        },
    }
    assert "private diagnostic detail" not in response.text


@pytest.mark.asyncio
async def test_web_search_health_check_uses_openai_search_response(monkeypatch):
    calls = []

    async def openai_search(request):
        calls.append(request)
        return {"success": True, "results": [], "metadata": {"provider": "openai"}}

    monkeypatch.setattr(main, "openai_web_search", openai_search)

    await main._check_web_search()

    assert len(calls) == 1
    assert isinstance(calls[0], WebSearchRequest)
    assert calls[0].query == "Current web search availability"
