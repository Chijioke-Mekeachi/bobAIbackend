import pytest

from app.webfetch import _validate_url, _resolve_and_validate

@pytest.mark.asyncio
async def test_ssrf_private_hosts_blocked(monkeypatch):
 import asyncio
 loop=asyncio.get_running_loop()
 async def fake(*a,**k): return [(None,None,None,None,("127.0.0.1",0))]
 monkeypatch.setattr(loop, "getaddrinfo", fake)
 with pytest.raises(ValueError): await _resolve_and_validate("localhost",80)

def test_nonstandard_ports_blocked():
 with pytest.raises(ValueError): _validate_url("http://example.com:8080")
