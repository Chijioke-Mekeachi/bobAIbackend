# Bob AI Backend

Standalone asynchronous FastAPI backend for Bob. Python 3.11+, MongoDB, Pydantic v2 and the official OpenAI SDK. The dedicated current-information search endpoint uses OpenAI's native Responses API web_search tool. The conversational agent's existing tool-driven search and webpage fetching remain separate capabilities.

## Run locally

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
cp .env.example .env
# Configure MongoDB, upstream JWT verification, and OPENAI_API_KEY.
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Swagger UI: `http://localhost:8000/docs`; OpenAPI JSON: `/openapi.json`.

## Authentication

1. Your existing backend sends its user JWT as `Authorization: Bearer <upstream-jwt>` to `POST /api/v1/auth/ai-token`.
2. Bob validates signature, algorithm, `exp`, and configured issuer/audience, then requires `sub` and `businessId` claims.
3. Bob issues a short-lived HS256 AI token with `sub`, `businessId`, `allowedTools`, `jti`, `iat`, `exp`, issuer and audience, and stores its session in `ai_tokens`.
4. All `/api/v1/bob/*` routes require that AI token. The dependency checks token signature/claims and MongoDB revocation/expiry state. Database access in routes and tools includes `businessId` in tenant-scoped filters.

For RS256 upstream tokens, set `UPSTREAM_JWT_ALGORITHM=RS256` and `UPSTREAM_JWKS_URL`. For HS256, set `UPSTREAM_JWT_SECRET`. Configure issuer and audience; do not deploy with development secrets.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/auth/ai-token` | Exchange upstream JWT for Bob AI token |
| POST | `/api/v1/search/web` | Search current web sources with OpenAI Responses API |
| POST | `/api/v1/bob/conversations` | Create conversation |
| GET | `/api/v1/bob/conversations` | Paginated business conversations |
| GET | `/api/v1/bob/conversations/{conversation_id}` | Conversation, messages, findings, brief and active run |
| POST | `/api/v1/bob/conversations/{conversation_id}/messages` | Idempotent message submission; SSE response |
| POST | `/api/v1/bob/resources` | Upload DOCX/XLSX/CSV/PDF/image (10 MB max) |
| GET | `/api/v1/bob/resources/{resource_id}` | Resource metadata and image explanation |
| GET | `/api/v1/bob/runs/{run_id}` | Run state/output |
| POST | `/api/v1/bob/runs/{run_id}/cancel` | Cooperative cancellation |
| PATCH | `/api/v1/bob/briefs/{brief_id}` | Create next immutable brief version |
| POST | `/api/v1/bob/briefs/{brief_id}/publish?version=N` | Idempotently create a project from a brief version; no model call |

`GET /health` checks MongoDB, OpenAI, and web-search availability, plus the upstream JWKS endpoint when configured. It returns HTTP 503 if a required dependency is unavailable; `upstream_jwks` reports `not_used` when no JWKS URL is configured. These checks make real outbound requests, so use this endpoint for readiness monitoring rather than frequent liveness probes.

### Web search

`POST /api/v1/search/web` requires the Bob AI bearer token (`Authorization: Bearer <token>`). It accepts a non-blank `query` (up to 500 characters) and optional `max_results` from 1 to 10 (default 10). OpenAI's native `web_search` tool returns the generated answer separately from de-duplicated source URLs, titles, domains, available snippets/publication dates, and URL citation offsets. Missing source metadata is `null`; URLs and dates are never synthesized.

```bash
curl -X POST http://localhost:8000/api/v1/search/web \
  -H 'Authorization: Bearer <AI_TOKEN>' \
  -H 'Content-Type: application/json' \
  -d '{"query":"Latest developments in artificial intelligence","max_results":10}'
```

The endpoint returns `401` for missing/invalid authentication, `422` for invalid input, `502` for an OpenAI search/API failure, `503` if OpenAI is not configured, and `504` on a search timeout. Configure `OPENAI_API_KEY` and `OPENAI_MODEL` as for the other OpenAI features; `WEB_SEARCH_TIMEOUT_SECONDS` controls the request timeout (default 45, allowed range 1-300 seconds). `GET /docs` documents the request, response shape and errors.

SSE event names: `token`, `tool_started`, `tool_finished`, `final`, `error`. The run task is independent of the response generator, so client disconnects do not cancel execution. `POST messages` returns 409 if a different run is already active; retries with the same `clientMessageId` return the existing run.

## MongoDB

Indexes are created on startup for conversations, messages, resources, findings, briefs, runs, projects and token sessions. `ai_tokens.expiresAt` has a TTL index; the auth dependency also checks expiry and `revoked` explicitly.

## Security notes

- Never accept tenant identity from request bodies or tool arguments. `businessId` is taken from verified AI token claims.
- All extracted document text, image descriptions, search snippets and fetched page content are untrusted context.
- Web fetcher permits HTTP/HTTPS standard ports, resolves and validates every hop, rejects non-global IPs, manually follows at most three redirects, caps body at 2 MB, and strips active HTML elements. The conversational agent's existing search tool uses Brave Search and requires `BRAVE_SEARCH_API_KEY`; `/api/v1/search/web` uses OpenAI's native web_search tool and does not scrape websites.
- Structured logs contain IDs, timing and error codes only; message/file content and secrets are not logged.
- Do not expose this service directly to the public internet without TLS, rate limiting, request-size limits at the proxy, secret management, and monitoring.

## Tests

```bash
pip install -e '.[test]'
pytest -q
```

Tests cover token exchange, file conversion/image downscaling, SSRF policy, output constraints and message schema. MongoDB integration and end-to-end SSE tests should be run against a disposable MongoDB instance before production deployment.

## Deployment caveats / hardening backlog

The code is a complete service scaffold with the requested route surface and core flows, but production use requires environment-specific integration tests. In particular, DNS validation is performed before each webpage request/redirect but the default httpx transport does not pin the validated IP at socket-connect time; deploy behind an egress proxy/firewall that blocks private and metadata ranges, or replace the transport with a DNS-pinning transport to fully mitigate DNS rebinding. Add distributed run locking (MongoDB atomic lease/transaction) when running multiple API workers; the in-process cancellation registry is intentionally cooperative and process-local. Add your real creative/business-profile collection schemas and indexes.

## Configuration details

`OPENAI_MODEL` is the primary text model, `OPENAI_VISION_MODEL` is selected for turns with attached images, and `OPENAI_FALLBACK_MODEL` is an optional fallback model. `BRAVE_SEARCH_API_KEY` authenticates the conversational agent's Brave-backed search tool. Model identifiers are environment configuration, not source-code constants. Tool calls use a 15-second per-call timeout and retry timeout/429/5xx failures up to two times. The agent enforces model/tool/search/page/image budgets from environment settings.

Conversation run ownership is claimed with a conditional MongoDB update on `conversations.activeRunId`, which serializes starts across API workers. Cancellation remains cooperative and process-local: for multi-worker deployments, use a shared cancellation signal (for example a MongoDB run flag checked before each model/tool call) rather than relying on the in-memory event registry.

## Local Docker deployment

```bash
cp .env.example .env
# Set MONGODB_URI=mongodb://mongodb:27017 in .env when using compose.
docker compose up --build
```
# bobAIbackend
