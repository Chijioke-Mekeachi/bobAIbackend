import time, jwt
from app.security import exchange_upstream_token
from app.config import get_settings

def test_jwt_to_ai_token_exchange():
 s=get_settings(); upstream=jwt.encode({"sub":"user-1","businessId":"biz-1","iat":int(time.time()),"exp":int(time.time())+600,"iss":s.upstream_jwt_issuer,"aud":s.upstream_jwt_audience},s.upstream_jwt_secret,algorithm="HS256")
 token, claims=exchange_upstream_token(upstream)
 decoded=jwt.decode(token,s.ai_token_secret,algorithms=["HS256"],issuer=s.ai_token_issuer,audience=s.ai_token_audience)
 assert decoded["sub"]=="user-1" and decoded["businessId"]=="biz-1" and claims["jti"]
