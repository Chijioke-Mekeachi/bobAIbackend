from types import SimpleNamespace

import httpx
import pytest
from openai import APIError

from app.config import get_settings
from app.main import app
from app.schemas import AuthContext
from app.schemas.web_search import WebSearchRequest
from app.security import get_ai_auth_context
from app.services import web_search
from app import agent


def _response(sources, text="Here is the current answer.", annotations=None):
    output = [{"type": "web_search_call", "action": {"sources": sources}}]
    if annotations is not None:
        output.append(
            {
                "type": "message",
                "content": [{"type": "output_text", "text": text, "annotations": annotations}],
            }
        )
    return {
        "id": "resp_test",
        "model": "gpt-4.1-mini",
        "output_text": text,
        "output": output,
    }


class _FakeClient:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.responses = self
        self.call = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def create(self, **kwargs):
        self.call = kwargs
        if self.error:
            raise self.error
        return self.response


@pytest.mark.asyncio
async def test_successful_search_returns_multiple_sources_and_citations(monkeypatch):
    monkeypatch.setattr(get_settings(), "openai_api_key", "test-key")
    response = _response(
        [
            {"url": "https://example.com/ai", "title": "AI update", "description": "First source"},
            {"url": "https://news.example.org/story", "title": "News story", "published_date": "2026-01-02"},
        ],
        annotations=[
            {
                "type": "url_citation",
                "url": "https://example.com/ai",
                "title": "AI update",
                "start_index": 0,
                "end_index": 12,
            }
        ],
    )
    client = _FakeClient(response=response)
    monkeypatch.setattr(web_search, "create_openai_client", lambda **_: client)

    result = await web_search.search_web(WebSearchRequest(query="latest AI news"))

    assert result.answer == "Here is the current answer."
    assert [source.url for source in result.results] == [
        "https://example.com/ai",
        "https://news.example.org/story",
    ]
    assert result.results[0].domain == "example.com"
    assert result.results[0].snippet == "First source"
    assert result.results[1].published_date == "2026-01-02"
    assert result.results[0].citation_start == 0
    assert result.results[0].citation_end == 12
    assert [citation.url for citation in result.citations] == [
        "https://example.com/ai",
        "https://news.example.org/story",
    ]
    assert client.call["model"] == get_settings().openai_model
    assert client.call["tools"] == [{"type": "web_search"}]
    assert client.call["input"] == "latest AI news"


@pytest.mark.asyncio
async def test_duplicate_urls_are_removed_and_result_limit_applied(monkeypatch):
    monkeypatch.setattr(get_settings(), "openai_api_key", "test-key")
    response = _response(
        [
            {"url": "https://example.com/a", "title": "First"},
            {"url": "https://example.com/a", "title": "Duplicate"},
            {"url": "https://example.net/b", "title": "Second"},
        ]
    )
    monkeypatch.setattr(web_search, "create_openai_client", lambda **_: _FakeClient(response=response))

    result = await web_search.search_web(WebSearchRequest(query="topic", max_results=1))

    assert len(result.results) == 1
    assert result.results[0].title == "First"
    assert result.metadata.results_count == 1


@pytest.mark.asyncio
async def test_missing_source_metadata_is_returned_as_null(monkeypatch):
    monkeypatch.setattr(get_settings(), "openai_api_key", "test-key")
    response = _response([{"url": "https://example.com/no-metadata"}])
    monkeypatch.setattr(web_search, "create_openai_client", lambda **_: _FakeClient(response=response))

    result = await web_search.search_web(WebSearchRequest(query="topic"))

    assert result.results[0].model_dump() == {
        "title": None,
        "url": "https://example.com/no-metadata",
        "domain": "example.com",
        "snippet": None,
        "published_date": None,
        "citation_start": None,
        "citation_end": None,
    }


@pytest.mark.asyncio
async def test_openai_api_error_is_reported_as_provider_error(monkeypatch):
    monkeypatch.setattr(get_settings(), "openai_api_key", "test-key")
    client = _FakeClient(
        error=APIError(
            "provider failure",
            request=SimpleNamespace(headers={}),
            body=None,
        )
    )
    monkeypatch.setattr(web_search, "create_openai_client", lambda **_: client)

    with pytest.raises(web_search.WebSearchProviderError):
        await web_search.search_web(WebSearchRequest(query="topic"))


@pytest.mark.asyncio
async def test_empty_search_results_are_successful_and_empty(monkeypatch):
    monkeypatch.setattr(get_settings(), "openai_api_key", "test-key")
    response = _response([])
    monkeypatch.setattr(web_search, "create_openai_client", lambda **_: _FakeClient(response=response))

    result = await web_search.search_web(WebSearchRequest(query="topic"))

    assert result.results == []
    assert result.citations == []
    assert result.metadata.results_count == 0


@pytest.mark.asyncio
async def test_agent_search_tool_uses_openai_web_search(monkeypatch):
    request_seen = []

    async def openai_search(request):
        request_seen.append(request)
        return web_search.WebSearchResponse(
            query=request.query,
            answer="Current answer",
            results=[],
            citations=[],
            metadata=web_search.WebSearchMetadata(results_count=0),
        )

    monkeypatch.setattr(agent, "openai_web_search", openai_search)

    result = await agent.execute_tool(
        "search_web",
        {"query": "latest news"},
        {"allowedTools": ["search_web"], "businessId": "business-1"},
        agent.RunLimits(),
    )

    assert request_seen[0].query == "latest news"
    assert result["answer"] == "Current answer"
    assert result["metadata"]["provider"] == "openai"


def test_search_request_rejects_blank_query_and_out_of_range_results():
    with pytest.raises(ValueError):
        WebSearchRequest(query="   ")
    with pytest.raises(ValueError):
        WebSearchRequest(query="topic", max_results=11)


@pytest.mark.asyncio
async def test_search_endpoint_validates_body_and_requires_auth(monkeypatch):
    async def authenticated_context():
        return AuthContext(
            user_id="user-1",
            business_id="business-1",
            jti="token-id",
            allowed_tools=[],
            token_exp=9999999999,
        )

    app.dependency_overrides[get_ai_auth_context] = authenticated_context
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            blank = await client.post("/api/v1/search/web", json={"query": " "})
            too_many = await client.post("/api/v1/search/web", json={"query": "topic", "max_results": 11})
        assert blank.status_code == 422
        assert too_many.status_code == 422
    finally:
        app.dependency_overrides.pop(get_ai_auth_context, None)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        unauthenticated = await client.post("/api/v1/search/web", json={"query": "topic"})
    assert unauthenticated.status_code == 401


@pytest.mark.asyncio
async def test_search_endpoint_returns_success_response(monkeypatch):
    async def authenticated_context():
        return AuthContext(
            user_id="user-1",
            business_id="business-1",
            jti="token-id",
            allowed_tools=[],
            token_exp=9999999999,
        )

    response = _response([{"url": "https://example.com", "title": "Example"}])
    monkeypatch.setattr(
        web_search,
        "create_openai_client",
        lambda **_: _FakeClient(response=response),
    )
    app.dependency_overrides[get_ai_auth_context] = authenticated_context
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            result = await client.post("/api/v1/search/web", json={"query": "topic"})
        assert result.status_code == 200
        assert result.json()["success"] is True
        assert result.json()["results"][0]["url"] == "https://example.com"
        assert result.json()["metadata"]["provider"] == "openai"
    finally:
        app.dependency_overrides.pop(get_ai_auth_context, None)


@pytest.mark.asyncio
async def test_search_endpoint_maps_provider_errors(monkeypatch):
    async def authenticated_context():
        return AuthContext(
            user_id="user-1",
            business_id="business-1",
            jti="token-id",
            allowed_tools=[],
            token_exp=9999999999,
        )

    async def provider_error(_):
        raise web_search.WebSearchProviderError

    app.dependency_overrides[get_ai_auth_context] = authenticated_context
    monkeypatch.setattr("app.api.v1.search.search_web", provider_error)
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/v1/search/web", json={"query": "topic"})
        assert response.status_code == 502
        assert response.json() == {"detail": "web_search_failed"}
    finally:
        app.dependency_overrides.pop(get_ai_auth_context, None)
