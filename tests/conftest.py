import os, pytest
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ.setdefault("UPSTREAM_JWT_SECRET", "test-upstream-secret-at-least-32-chars")
os.environ.setdefault("UPSTREAM_JWT_ISSUER", "https://issuer.test")
os.environ.setdefault("UPSTREAM_JWT_AUDIENCE", "bob-ai")
os.environ.setdefault("AI_TOKEN_SECRET", "test-ai-secret-at-least-32-characters-long")
