import logging
from urllib.parse import urlsplit

import httpx

from ..config import get_settings
from ..schemas.web_search import (
    WebSearchCitation,
    WebSearchMetadata,
    WebSearchRequest,
    WebSearchResponse,
    WebSearchResult,
)

log = logging.getLogger("bob.web_search")


class WebSearchNotConfigured(Exception):
    pass


class WebSearchTimeout(Exception):
    pass


class WebSearchProviderError(Exception):
    pass


def _domain(url: str) -> str | None:
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None


async def search_web(request: WebSearchRequest) -> WebSearchResponse:
    settings = get_settings()
    api_key = settings.brave_search_api_key
    if not api_key:
        raise WebSearchNotConfigured

    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
            response = await client.get(
                "https://api.search.brave.com/res/v1/web/search",
                params={"q": request.query, "count": request.max_results},
                headers={"Accept": "application/json", "X-Subscription-Token": api_key},
            )
        if response.status_code in (401, 403):
            raise WebSearchProviderError("search_api_auth_failed")
        if response.status_code == 429:
            raise WebSearchProviderError("search_rate_limited")
        if response.status_code >= 400:
            raise WebSearchProviderError("search_api_request_failed")

        payload = response.json()
        items = payload.get("web", {}).get("results", []) if isinstance(payload, dict) else []
        if not isinstance(items, list):
            raise WebSearchProviderError("invalid_search_response")

        results: list[WebSearchResult] = []
        citations: list[WebSearchCitation] = []
        seen: set[str] = set()
        for item in items[:request.max_results]:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            if not isinstance(url, str) or not url or url in seen:
                continue
            seen.add(url)
            title = item.get("title")
            snippet = item.get("description")
            published = item.get("age") or item.get("published_date")
            result = WebSearchResult(
                title=title if isinstance(title, str) else None,
                url=url,
                domain=_domain(url),
                snippet=snippet if isinstance(snippet, str) else None,
                published_date=published if isinstance(published, str) else None,
            )
            results.append(result)
            citations.append(WebSearchCitation(url=url, title=result.title))

        return WebSearchResponse(
            query=request.query,
            answer="",
            results=results,
            citations=citations,
            metadata=WebSearchMetadata(provider="brave", results_count=len(results)),
        )
    except httpx.TimeoutException as exc:
        log.warning("Brave web search timed out")
        raise WebSearchTimeout from exc
    except WebSearchNotConfigured:
        raise
    except WebSearchProviderError:
        raise
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        log.warning("Brave web search failed: error_type=%s", type(exc).__name__)
        raise WebSearchProviderError("search_fetch_failed") from exc
