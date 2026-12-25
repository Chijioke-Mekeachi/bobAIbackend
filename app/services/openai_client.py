from openai import AsyncOpenAI

from ..config import get_settings


def create_openai_client(*, timeout: float | None = None, max_retries: int = 2) -> AsyncOpenAI:
    api_key = get_settings().openai_api_key
    if not api_key:
        raise RuntimeError("openai_not_configured")
    return AsyncOpenAI(api_key=api_key, timeout=timeout, max_retries=max_retries)
