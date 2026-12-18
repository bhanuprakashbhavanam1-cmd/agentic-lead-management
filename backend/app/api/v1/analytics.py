from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
def analytics_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return AnalyticsService(db).overview(current_user.workspace_id)


@router.get("/leads-over-time")
def analytics_leads_over_time(
    days: int = Query(default=30, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AnalyticsService(db).leads_over_time(current_user.workspace_id, days=days)


@router.get("/source-performance")
def analytics_source_performance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AnalyticsService(db).source_performance(current_user.workspace_id)


@router.get("/qualification-distribution")
def analytics_qualification_distribution(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AnalyticsService(db).qualification_distribution(current_user.workspace_id)


@router.get("/conversion-funnel")
def analytics_conversion_funnel(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AnalyticsService(db).conversion_funnel(current_user.workspace_id)


@router.get("/confidence-distribution")
def analytics_confidence_distribution(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AnalyticsService(db).confidence_distribution(current_user.workspace_id)


@router.get("/followup-performance")
def analytics_followup_performance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AnalyticsService(db).followup_performance(current_user.workspace_id)


@router.get("/owner-performance")
def analytics_owner_performance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AnalyticsService(db).owner_performance(current_user.workspace_id)
