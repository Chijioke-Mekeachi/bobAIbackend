# Bob AI Backend

Standalone asynchronous FastAPI backend for Bob. Python 3.11+, MongoDB, Pydantic v2 and the official OpenAI SDK.

## Search

Web search uses Brave Search. Set `BRAVE_SEARCH_API_KEY` in `.env`. The configured search provider is used by:

- `POST /api/v1/search/web`
- The conversational agent's `search_web` tool
- The web-search health check

Search results are untrusted. Original Brave URLs, titles, descriptions, domains and available publication metadata are preserved and duplicate URLs are removed.

## Run locally

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Swagger UI: `http://localhost:8000/docs`; OpenAPI JSON: `/openapi.json`.

## Authentication

The existing upstream JWT exchange remains at `POST /api/v1/auth/ai-token`. Bob API routes require the issued AI bearer token.

For upstream RS256 tokens, set `UPSTREAM_JWT_ALGORITHM=RS256` and `UPSTREAM_JWKS_URL`. For HS256, set `UPSTREAM_JWT_SECRET`, issuer and audience.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/auth/ai-token` | Exchange upstream JWT for Bob AI token |
| POST | `/api/v1/search/web` | Search current web sources with Brave |
| POST | `/api/v1/bob/conversations` | Create conversation |
| GET | `/api/v1/bob/conversations` | Paginated business conversations |
| GET | `/api/v1/bob/conversations/{conversation_id}` | Conversation, messages, findings, brief and active run |
| POST | `/api/v1/bob/conversations/{conversation_id}/messages` | Idempotent message submission and SSE response |
| POST | `/api/v1/bob/resources` | Upload a supported document or image |
| GET | `/api/v1/bob/resources/{resource_id}` | Resource metadata and image explanation |
| GET | `/api/v1/bob/runs/{run_id}` | Run state and result |
| POST | `/api/v1/bob/runs/{run_id}/cancel` | Cancellation request |
| PATCH | `/api/v1/bob/briefs/{brief_id}` | Create the next immutable brief version |
| POST | `/api/v1/bob/briefs/{brief_id}/publish?version=N` | Publish a reviewed brief version |

`POST /api/v1/search/web` requires `Authorization: Bearer <AI_TOKEN>` and accepts:

```json
{
  "query": "Latest developments in artificial intelligence",
  "max_results": 10
}
```

Errors: `401` missing or invalid authentication, `422` invalid input, `502` Brave API failure, `503` Brave key not configured, and `504` search timeout.

## Supported resources

PDF, DOCX, TXT, Markdown, PNG, JPG/JPEG and WebP uploads are accepted. PDF extraction is limited to 50 pages and uploads are limited to 10 MB. Images are described by the configured vision model and image bytes are not retained after processing.

## Security

- User and business identity are taken from authenticated AI tokens, never tool arguments or model output.
- Search and fetched text are treated as untrusted data.
- Web fetches allow HTTP/HTTPS standard ports, block non-global IPs, follow at most three redirects, and cap page bodies at 2 MB.
- Secrets are not logged.
- Chat never executes project publication; project publication requires the separate publish endpoint.

## Tests

```bash
pip install -e '.[test]'
pytest -q
```
