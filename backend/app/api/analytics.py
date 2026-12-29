from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.analytics import OverviewAnalyticsResponse
from app.services.analytics import build_overview_analytics

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=OverviewAnalyticsResponse)
def get_overview_analytics(db: Session = Depends(get_db)) -> OverviewAnalyticsResponse:
    return build_overview_analytics(db)
