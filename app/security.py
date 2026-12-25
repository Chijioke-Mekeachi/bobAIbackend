import time, uuid
from typing import Any
import jwt
from jwt import PyJWKClient
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from .config import get_settings
from .schemas import AuthContext

bearer = HTTPBearer(auto_error=False)

class TokenError(Exception): pass

def _decode_upstream(token: str) -> dict[str, Any]:
    s = get_settings()
    options = {"require": ["sub", "exp", "iat"]}
    kwargs: dict[str, Any] = {"algorithms": [s.upstream_jwt_algorithm], "options": options}
    if s.upstream_jwt_issuer: kwargs["issuer"] = s.upstream_jwt_issuer
    if s.upstream_jwt_audience: kwargs["audience"] = s.upstream_jwt_audience
    try:
        if s.upstream_jwks_url:
            key = PyJWKClient(s.upstream_jwks_url).get_signing_key_from_jwt(token).key
            return jwt.decode(token, key, **kwargs)
        if not s.upstream_jwt_secret:
            raise TokenError("upstream_verification_not_configured")
        return jwt.decode(token, s.upstream_jwt_secret, **kwargs)
    except TokenError: raise
    except Exception as exc: raise TokenError("invalid_upstream_token") from exc

def exchange_upstream_token(token: str, business_claim: str = "businessId") -> tuple[str, dict]:
    s = get_settings(); claims = _decode_upstream(token)
    user_id = str(claims.get("sub", "")); business_id = str(claims.get(business_claim, ""))
    if not user_id or not business_id: raise TokenError("missing_identity_claims")
    now = int(time.time()); jti = str(uuid.uuid4()); exp = min(int(claims["exp"]), now + s.ai_token_ttl_seconds)
    if exp <= now: raise TokenError("upstream_token_expired")
    payload = {"sub": user_id, "businessId": business_id,
               "allowedTools": ["get_business_context", "list_resources", "read_resource", "search_web", "fetch_webpage", "search_creatives", "get_creative"],
               "jti": jti, "iat": now, "exp": exp, "iss": s.ai_token_issuer, "aud": s.ai_token_audience}
    return jwt.encode(payload, s.ai_token_secret, algorithm="HS256"), payload

async def get_ai_auth_context(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> AuthContext:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "missing_bearer_token")
    s = get_settings()
    try:
        p = jwt.decode(credentials.credentials, s.ai_token_secret, algorithms=["HS256"], issuer=s.ai_token_issuer, audience=s.ai_token_audience,
                       options={"require": ["sub", "businessId", "jti", "iat", "exp", "allowedTools"]})
    except Exception: raise HTTPException(401, "invalid_ai_token")
    db = getattr(__import__("app.db", fromlist=["database"]), "database", None)
    if db is None: raise HTTPException(503, "database_unavailable")
    session = await db.ai_tokens.find_one({"jti": p["jti"], "businessId": p["businessId"]})
    if not session or session.get("revoked") or session.get("expiresAt", 0) <= int(time.time()):
        raise HTTPException(401, "ai_token_revoked_or_expired")
    return AuthContext(user_id=str(p["sub"]), business_id=str(p["businessId"]), jti=p["jti"],
                       allowed_tools=p["allowedTools"], token_exp=p["exp"])
