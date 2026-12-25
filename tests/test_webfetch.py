import httpx
import pytest

from app import webfetch
from app.config import get_settings
from app.webfetch import _validate_url, _resolve_and_validate, search_web

@pytest.mark.asyncio
async def test_ssrf_private_hosts_blocked(monkeypatch):
 import asyncio
 loop=asyncio.get_running_loop()
 async def fake(*a,**k): return [(None,None,None,None,("127.0.0.1",0))]
 monkeypatch.setattr(loop, "getaddrinfo", fake)
 with pytest.raises(ValueError): await _resolve_and_validate("localhost",80)

def test_nonstandard_ports_blocked():
 with pytest.raises(ValueError): _validate_url("http://example.com:8080")

def _mock_brave_response(monkeypatch, response):
 requests=[]
 async_client=httpx.AsyncClient
 def handler(request):
  requests.append(request)
  return response
 def client_factory(*args,**kwargs):
  kwargs["transport"]=httpx.MockTransport(handler)
  return async_client(*args,**kwargs)
 monkeypatch.setattr(webfetch.httpx, "AsyncClient", client_factory)
 return requests

@pytest.mark.asyncio
async def test_search_web_uses_brave_api(monkeypatch):
 monkeypatch.setattr(get_settings(), "brave_search_api_key", "test-api-key")
 requests=_mock_brave_response(
  monkeypatch,
  httpx.Response(200,json={"web":{"results":[{"title":"Example","url":"https://example.com","description":"Example result"}]}}),
 )

 result=await search_web("example query")

 assert requests[0].url.host=="api.search.brave.com"
 assert requests[0].headers["X-Subscription-Token"]=="test-api-key"
 assert requests[0].url.params["q"]=="example query"
 assert result=={"status":"ok","results":[{"title":"Example","url":"https://example.com","snippet":"Example result"}]}

@pytest.mark.asyncio
async def test_search_web_requires_api_key(monkeypatch):
 monkeypatch.setattr(get_settings(), "brave_search_api_key", None)

 assert await search_web("example query")=={"status":"unavailable","error":"search_api_key_missing"}

@pytest.mark.asyncio
async def test_search_web_reports_rate_limit(monkeypatch):
 monkeypatch.setattr(get_settings(), "brave_search_api_key", "test-api-key")
 _mock_brave_response(monkeypatch, httpx.Response(429))

 result=await search_web("example query")

 assert result=={"status":"unavailable","error":"search_rate_limited"}
