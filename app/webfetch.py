import asyncio, ipaddress, socket
from urllib.parse import urljoin, urlparse
import httpx
from bs4 import BeautifulSoup
from .schemas import ToolResult

MAX_BODY = 2 * 1024 * 1024
HEADERS = {"User-Agent": "BobResearchBot/1.0 (+https://example.invalid/bot)"}

def _validate_url(url: str) -> tuple[str, int]:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        raise ValueError("blocked_url")
    port = p.port or (443 if p.scheme == "https" else 80)
    if port not in (80, 443) or (p.scheme == "http" and port != 80) or (p.scheme == "https" and port != 443):
        raise ValueError("blocked_port")
    return p.hostname, port

async def _resolve_and_validate(host: str, port: int):
    try:
        records = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as e: raise ValueError("dns_resolution_failed") from e
    if not records: raise ValueError("dns_resolution_failed")
    for rec in records:
        ip = ipaddress.ip_address(rec[4][0].split("%", 1)[0])
        # is_global excludes private, loopback, link-local, multicast, reserved and CGNAT.
        if not ip.is_global: raise ValueError("blocked_ip_address")

async def fetch_page(url: str) -> dict:
    current = url
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False, headers=HEADERS) as client:
            for hop in range(4):
                host, port = _validate_url(current); await _resolve_and_validate(host, port)
                async with client.stream("GET", current) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        if hop >= 3: return {"status":"blocked", "error":"redirect_limit"}
                        loc = response.headers.get("location")
                        if not loc: return {"status":"unreadable", "error":"redirect_without_location"}
                        current = urljoin(current, loc); continue
                    if response.status_code >= 400: return {"status":"unreadable", "httpStatus":response.status_code}
                    chunks=[]; size=0
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > MAX_BODY: return {"status":"too_large"}
                        chunks.append(chunk)
                    raw = b"".join(chunks)
                    ctype = response.headers.get("content-type", "")
                    if "html" not in ctype and not raw.lstrip().startswith((b"<!DOCTYPE html", b"<html", b"<HTML")):
                        return {"status":"unreadable", "error":"not_html"}
                    soup = BeautifulSoup(raw, "lxml")
                    for tag in soup(["script", "style", "noscript", "iframe", "svg", "form"]): tag.decompose()
                    title = soup.title.get_text(" ", strip=True) if soup.title else ""
                    root = soup.body or soup
                    text = "\n".join(x.strip() for x in root.get_text("\n").splitlines() if x.strip())
                    links=[]
                    for a in soup.find_all("a", href=True)[:100]:
                        links.append({"text":a.get_text(" ", strip=True)[:200], "url":urljoin(current, a["href"])})
                    if any(x in (title + " " + text[:1000]).lower() for x in ("captcha", "verify you are human", "unusual traffic", "access denied")):
                        return {"status":"blocked", "error":"anti_bot_or_captcha"}
                    return {"status":"ok", "url":current, "title":title[:500], "text":text[:30000], "links":links}
    except httpx.TimeoutException: return {"status":"timeout"}
    except (ValueError, httpx.InvalidURL): return {"status":"blocked", "error":"unsafe_or_invalid_url"}
    except Exception: return {"status":"unreadable", "error":"fetch_failed"}
    return {"status":"blocked", "error":"redirect_limit"}

async def search_web(query: str) -> dict:
    # HTML search only. Anti-bot responses are surfaced, never bypassed.
    from urllib.parse import quote_plus
    result = await fetch_page("https://html.duckduckgo.com/html/?q=" + quote_plus(query))
    if result.get("status") != "ok": return result
    soup = BeautifulSoup(result.get("text", ""), "lxml")
    # fetch_page returns cleaned text, so fetch raw search result separately for result anchors.
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False, headers=HEADERS) as client:
            await _resolve_and_validate("html.duckduckgo.com", 443)
            r = await client.get("https://html.duckduckgo.com/html/?q=" + quote_plus(query))
            if r.status_code in (403, 429, 503) or "captcha" in r.text.lower(): return {"status":"blocked", "error":"anti_bot_or_captcha"}
            page = BeautifulSoup(r.text[:MAX_BODY], "lxml"); results=[]
            for item in page.select(".result")[:10]:
                a = item.select_one("a.result__a"); snippet=item.select_one(".result__snippet")
                if a: results.append({"title":a.get_text(" ", strip=True), "url":a.get("href", ""), "snippet":snippet.get_text(" ", strip=True) if snippet else ""})
            return {"status":"ok" if results else "unreadable", "results":results}
    except httpx.TimeoutException: return {"status":"timeout"}
    except Exception: return {"status":"unreadable", "error":"search_fetch_failed"}
