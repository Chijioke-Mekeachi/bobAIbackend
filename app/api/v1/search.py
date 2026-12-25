from fastapi import APIRouter, Depends, HTTPException

from ...schemas import AuthContext
from ...schemas.web_search import WebSearchRequest, WebSearchResponse
from ...security import get_ai_auth_context
from ...services.web_search import (
    WebSearchNotConfigured,
    WebSearchProviderError,
    WebSearchTimeout,
    search_web,
)

router = APIRouter(prefix="/api/v1/search", tags=["search"])


@router.post(
    "/web",
    response_model=WebSearchResponse,
    summary="Search the web with OpenAI",
    description=(
        "Use OpenAI's native web_search tool to answer a current-information query. "
        "Returns the generated answer separately from source URLs and citations. "
        "Requires a valid Bob AI bearer token."
    ),
    responses={
        200: {
            "description": "Answer and source data returned by OpenAI's web search.",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "query": "Latest developments in artificial intelligence",
                        "answer": "<OpenAI-generated answer>",
                        "results": [],
                        "citations": [],
                        "metadata": {
                            "provider": "openai",
                            "search_enabled": True,
                            "results_count": 0,
                            "response_id": None,
                            "model": None,
                        },
                    }
                }
            },
        },
        401: {"description": "Missing, invalid, revoked, or expired AI bearer token."},
        422: {"description": "Invalid query or max_results value."},
        502: {"description": "OpenAI web search failed."},
        503: {"description": "OpenAI is not configured."},
        504: {"description": "OpenAI web search timed out."},
    },
)
async def web_search(
    body: WebSearchRequest,
    _ctx: AuthContext = Depends(get_ai_auth_context),
) -> WebSearchResponse:
    try:
        return await search_web(body)
    except WebSearchNotConfigured as exc:
        raise HTTPException(status_code=503, detail="openai_not_configured") from exc
    except WebSearchTimeout as exc:
        raise HTTPException(status_code=504, detail="web_search_timeout") from exc
    except WebSearchProviderError as exc:
        raise HTTPException(status_code=502, detail="web_search_failed") from exc
