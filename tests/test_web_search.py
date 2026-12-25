import httpx
import pytest

from app import agent, webfetch
from app.config import get_settings
from app.main import app
from app.schemas import AuthContext
from app.schemas.web_search import WebSearchRequest
from app.security import get_ai_auth_context
from app.services import web_search


def _mock_client(monkeypatch, response):
    requests = []
    async_client = httpx.AsyncClient

    def handler(request):
        requests.append(request)
        return response

    def client_factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return async_client(*args, **kwargs)

    monkeypatch.setattr(web_search.httpx, "AsyncClient", client_factory)
    return requests


@pytest.mark.asyncio
async def test_successful_brave_search(monkeypatch):
    monkeypatch.setattr(get_settings(), "brave_search_api_key", "test-key")
    requests = _mock_client(monkeypatch, httpx.Response(200, json={
        "web": {"results": [
            {"title": "Example", "url": "https://example.com/article", "description": "Description"},
            {"title": "Duplicate", "url": "https://example.com/article", "description": "Duplicate"},
            {"title": "Second", "url": "https://second.example.org/story", "description": "More"},
        ]}
    }))

    result = await web_search.search_web(WebSearchRequest(query="latest news"))

    assert requests[0].url.host == "api.search.brave.com"
    assert requests[0].headers["X-Subscription-Token"] == "test-key"
    assert [item.url for item in result.results] == [
        "https://example.com/article",
        "https://second.example.org/story",
    ]
    assert result.metadata.provider == "brave"


@pytest.mark.asyncio
async def test_missing_brave_key(monkeypatch):
    monkeypatch.setattr(get_settings(), "brave_search_api_key", None)
    with pytest.raises(web_search.WebSearchNotConfigured):
        await web_search.search_web(WebSearchRequest(query="topic"))


@pytest.mark.asyncio
async def test_brave_rate_limit(monkeypatch):
    monkeypatch.setattr(get_settings(), "brave_search_api_key", "test-key")
    _mock_client(monkeypatch, httpx.Response(429))
    with pytest.raises(web_search.WebSearchProviderError):
        await web_search.search_web(WebSearchRequest(query="topic"))


@pytest.mark.asyncio
async def test_empty_brave_results(monkeypatch):
    monkeypatch.setattr(get_settings(), "brave_search_api_key", "test-key")
    _mock_client(monkeypatch, httpx.Response(200, json={"web": {"results": []}}))
    result = await web_search.search_web(WebSearchRequest(query="topic"))
    assert result.results == []
    assert result.metadata.results_count == 0


def test_invalid_request():
    with pytest.raises(ValueError):
        WebSearchRequest(query=" ")
    with pytest.raises(ValueError):
        WebSearchRequest(query="topic", max_results=11)


@pytest.mark.asyncio
async def test_agent_search_uses_brave(monkeypatch):
    seen = []

    async def brave_search(request):
        seen.append(request)
        return web_search.WebSearchResponse(
            query=request.query,
            answer="",
            results=[],
            citations=[],
            metadata=web_search.WebSearchMetadata(provider="brave", results_count=0),
        )

    monkeypatch.setattr(agent, "brave_web_search", brave_search)
    result = await agent.execute_tool(
        "search_web",
        {"query": "latest news"},
        {"allowedTools": ["search_web"], "businessId": "business-1"},
        agent.RunLimits(),
    )
    assert seen[0].query == "latest news"
    assert result["metadata"]["provider"] == "brave"


@pytest.mark.asyncio
async def test_search_endpoint_requires_auth():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/v1/search/web", json={"query": "topic"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_search_endpoint_success(monkeypatch):
    async def authenticated_context():
        return AuthContext(
            user_id="user-1",
            business_id="business-1",
            jti="token-id",
            allowed_tools=[],
            token_exp=9999999999,
        )

    app.dependency_overrides[get_ai_auth_context] = authenticated_context
    async def brave_search(_request):
        return web_search.WebSearchResponse(
            query="topic",
            answer="",
            results=[],
            citations=[],
            metadata=web_search.WebSearchMetadata(provider="brave", results_count=0),
        )

    monkeypatch.setattr("app.api.v1.search.search_web", brave_search)
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/v1/search/web", json={"query": "topic"})
        assert response.status_code == 200
        assert response.json()["metadata"]["provider"] == "brave"
    finally:
        app.dependency_overrides.pop(get_ai_auth_context, None)
