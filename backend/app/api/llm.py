from __future__ import annotations

from fastapi import APIRouter, Query, Request

from app.core.config import get_settings
from app.core.rate_limit import get_client_ip, rate_limiter
from app.llm.provider import get_llm_provider
from app.schemas.llm import LLMStatusResponse

router = APIRouter(prefix="/llm", tags=["llm"])


@router.get("/status", response_model=LLMStatusResponse)
def llm_status(
    request: Request,
    verify: bool = Query(
        default=False,
        description="When true, contacts Groq API to verify credentials and configured model availability.",
    )
) -> LLMStatusResponse:
    if verify:
        settings = get_settings()
        rate_limiter.check(f"ai:{get_client_ip(request)}", settings.rate_limit_ai_per_minute)
    provider = get_llm_provider()
    return provider.get_status(verify=verify)
