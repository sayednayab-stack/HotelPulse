"""Alert management API endpoints — surge warnings, weather advisories, event alerts."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.alert import AlertRead, AlertListResponse, AlertStats, AlertGenerateResponse
from app.services.alert_service import alert_service
from app.database import get_db

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=AlertListResponse)
async def list_alerts(
    severity: str | None = None,
    city: str | None = None,
    category: str | None = None,
    is_acknowledged: bool | None = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List alerts with optional filters.

    By default returns only non-acknowledged alerts.
    Set ``is_acknowledged=true`` to include all alerts regardless of status.
    """
    result = await alert_service.get_active_alerts(
        db=db,
        severity=severity,
        city=city,
        category=category,
        page=page,
        page_size=page_size,
        include_acknowledged=bool(is_acknowledged),
    )
    return AlertListResponse(**result)


@router.get("/stats", response_model=AlertStats)
async def alert_statistics(db: AsyncSession = Depends(get_db)):
    """Get aggregate alert statistics — counts by severity, category, city."""
    stats = await alert_service.get_alert_stats(db)
    return AlertStats(**stats)


@router.post("/generate", response_model=AlertGenerateResponse)
async def generate_alerts(db: AsyncSession = Depends(get_db)):
    """Scan recent signals and generate alerts based on configured rules.

    Rules evaluated:
    - Critical surge:    confidence > 85% AND impact > 25%
    - High surge:        confidence > 70% AND impact > 15%
    - Medium signal:     confidence > 50% AND impact > 10%
    - Weather advisory:  weather signals with rain/storm keywords
    - City cluster:      3+ signals in the same city within 7 days
    """
    result = await alert_service.generate_alerts(db)
    return AlertGenerateResponse(
        alerts_generated=result["generated"],
        alerts_active=sum(result.get("by_severity", {}).values()),
        total_active=result["total_active"],
    )


@router.post("/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str, db: AsyncSession = Depends(get_db)):
    """Mark an alert as acknowledged by the user."""
    try:
        aid = uuid.UUID(alert_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid alert ID format")

    alert = await alert_service.acknowledge_alert(aid, db)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    return {
        "status": "acknowledged",
        "alert_id": alert_id,
        "acknowledged_at": alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
    }
