"""Signals Intelligence API endpoints.

Provides:
- ``GET /intelligence/heatmap`` — city demand heatmap (all cities ranked)
- ``GET /intelligence/city/{city}`` — detailed intelligence for a single city
- ``GET /intelligence/trends`` — trend analytics over time
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.intelligence import (
    HeatmapResponse,
    CityDetailResponse,
    IntelligenceTrendsResponse,
)
from app.services.intelligence_service import intelligence_service

router = APIRouter(prefix="/intelligence", tags=["intelligence"])


@router.get("/heatmap", response_model=HeatmapResponse)
async def city_demand_heatmap(
    days_ahead: int = Query(30, ge=1, le=90, description="Forecast horizon in days"),
    min_signals: int = Query(1, ge=0, le=100, description="Minimum signals for a city to appear"),
    db: AsyncSession = Depends(get_db),
):
    """Get city demand heatmap — all cities ranked by demand intelligence score.

    Returns each city with:
    - Composite demand score (0–100)
    - Severity (low/medium/high/critical)
    - Signal count, impact, top categories
    - Anomaly flags
    - Revenue impact estimates
    - Trend direction
    """
    result = await intelligence_service.get_heatmap(
        db, days_ahead=days_ahead, min_signals=min_signals,
    )
    return HeatmapResponse(**result)


@router.get("/city/{city}", response_model=CityDetailResponse)
async def city_intelligence_detail(
    city: str,
    days_ahead: int = Query(30, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
):
    """Get detailed demand intelligence for a specific city.

    Includes:
    - Full score breakdown
    - Signal timeline (upcoming events)
    - Top signals by impact
    - Anomaly detection results
    - Revenue impact estimates
    - Trend analysis
    - AI-generated insights
    """
    result = await intelligence_service.get_city_detail(
        db, city=city, days_ahead=days_ahead,
    )
    if not result:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=404,
            detail=f"No intelligence data found for city: {city}",
        )
    return CityDetailResponse(**result)


@router.get("/trends", response_model=IntelligenceTrendsResponse)
async def intelligence_trends(
    city: str | None = Query(None, description="Filter to a specific city"),
    days_back: int = Query(30, ge=7, le=365, description="Lookback period in days"),
    db: AsyncSession = Depends(get_db),
):
    """Get demand trend analytics over time.

    Returns:
    - Daily demand score time series
    - Trend direction (rising/stable/declining)
    - Signal velocity (signals per day)
    - Aggregate metrics (avg/peak score)
    - Human-readable insights
    """
    result = await intelligence_service.get_trends(
        db, city=city, days_back=days_back,
    )
    return IntelligenceTrendsResponse(**result)
