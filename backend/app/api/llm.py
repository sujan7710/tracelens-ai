from __future__ import annotations

from fastapi import APIRouter, Query

from app.llm.provider import get_llm_provider
from app.schemas.llm import LLMStatusResponse

router = APIRouter(prefix="/llm", tags=["llm"])


@router.get("/status", response_model=LLMStatusResponse)
def llm_status(
    verify: bool = Query(
        default=False,
        description="When true, contacts Groq API to verify credentials and configured model availability.",
    )
) -> LLMStatusResponse:
    provider = get_llm_provider()
    return provider.get_status(verify=verify)
