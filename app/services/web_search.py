import logging
from typing import Any
from urllib.parse import urlsplit

from openai import APIError, APITimeoutError

from ..config import get_settings
from ..schemas.web_search import (
    WebSearchCitation,
    WebSearchMetadata,
    WebSearchRequest,
    WebSearchResponse,
    WebSearchResult,
)
from .openai_client import create_openai_client

log = logging.getLogger("bob.web_search")


class WebSearchNotConfigured(Exception):
    pass


class WebSearchTimeout(Exception):
    pass


class WebSearchProviderError(Exception):
    pass


def _value(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _source_date(source: Any) -> str | None:
    for key in ("published_date", "published_at", "date"):
        value = _value(source, key)
        if isinstance(value, str) and value:
            return value
    return None


def _domain(url: str) -> str | None:
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None


def _response_to_result(response: Any, request: WebSearchRequest) -> WebSearchResponse:
    answer = _value(response, "output_text", "") or ""
    output = _value(response, "output", []) or []
    sources_by_url: dict[str, dict[str, Any]] = {}
    citations_by_url: dict[str, WebSearchCitation] = {}

    for item in output:
        item_type = _value(item, "type")
        action = _value(item, "action")
        for source in _value(action, "sources", []) or []:
            url = _value(source, "url")
            if not isinstance(url, str) or not url:
                continue
            entry = sources_by_url.setdefault(url, {"url": url})
            for key in ("title", "snippet", "description"):
                value = _value(source, key)
                if isinstance(value, str) and value and not entry.get(key):
                    entry[key] = value
            published_date = _source_date(source)
            if published_date and not entry.get("published_date"):
                entry["published_date"] = published_date

        if item_type != "message":
            continue
        for content in _value(item, "content", []) or []:
            for annotation in _value(content, "annotations", []) or []:
                if _value(annotation, "type") != "url_citation":
                    continue
                url = _value(annotation, "url")
                if not isinstance(url, str) or not url:
                    continue
                start = _value(annotation, "start_index")
                end = _value(annotation, "end_index")
                if not isinstance(start, int) or isinstance(start, bool):
                    start = None
                if not isinstance(end, int) or isinstance(end, bool):
                    end = None
                entry = sources_by_url.setdefault(url, {"url": url})
                title = _value(annotation, "title")
                if isinstance(title, str) and title and not entry.get("title"):
                    entry["title"] = title
                if url not in citations_by_url:
                    citations_by_url[url] = WebSearchCitation(
                        url=url,
                        title=(
                            title
                            if isinstance(title, str) and title
                            else entry.get("title")
                        ),
                        citation_start=start,
                        citation_end=end,
                    )

    results: list[WebSearchResult] = []
    for url, source in sources_by_url.items():
        if len(results) >= request.max_results:
            break
        citation = citations_by_url.get(url)
        results.append(
            WebSearchResult(
                title=source.get("title"),
                url=url,
                domain=_domain(url),
                snippet=(
                    source.get("snippet")
                    or source.get("description")
                ),
                published_date=source.get("published_date"),
                citation_start=citation.citation_start if citation else None,
                citation_end=citation.citation_end if citation else None,
            )
        )

    citations = [
        citations_by_url.get(result.url)
        or WebSearchCitation(
            url=result.url,
            title=result.title,
            citation_start=result.citation_start,
            citation_end=result.citation_end,
        )
        for result in results
    ]
    return WebSearchResponse(
        query=request.query,
        answer=answer,
        results=results,
        citations=citations,
        metadata=WebSearchMetadata(
            results_count=len(results),
            response_id=_value(response, "id"),
            model=_value(response, "model"),
        ),
    )


async def search_web(request: WebSearchRequest) -> WebSearchResponse:
    settings = get_settings()
    if not settings.openai_api_key:
        raise WebSearchNotConfigured

    try:
        async with create_openai_client(timeout=settings.web_search_timeout_seconds) as client:
            response = await client.responses.create(
                model=settings.openai_model,
                tools=[{"type": "web_search"}],
                input=request.query,
                max_output_tokens=settings.openai_max_output_tokens,
                include=["web_search_call.action.sources"],
            )
    except APITimeoutError as exc:
        log.warning("OpenAI web search timed out: error_type=%s", type(exc).__name__)
        raise WebSearchTimeout from exc
    except APIError as exc:
        log.warning("OpenAI web search failed: error_type=%s", type(exc).__name__)
        raise WebSearchProviderError from exc
    except RuntimeError as exc:
        if str(exc) == "openai_not_configured":
            raise WebSearchNotConfigured from exc
        log.warning("OpenAI web search failed: error_type=%s", type(exc).__name__)
        raise WebSearchProviderError from exc
    except Exception as exc:
        log.warning("OpenAI web search failed: error_type=%s", type(exc).__name__)
        raise WebSearchProviderError from exc

    try:
        return _response_to_result(response, request)
    except Exception as exc:
        log.warning("OpenAI web search response could not be parsed: error_type=%s", type(exc).__name__)
        raise WebSearchProviderError from exc
