"""Property management API endpoints."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.schemas.property import PropertyCreate, PropertyRead, PropertyUpdate
from app.services.forecast_service import forecast_service
from app.models.property import Property
from app.database import get_db

router = APIRouter(prefix="/properties", tags=["properties"])


@router.get("", response_model=list[PropertyRead])
async def list_properties(
    city: str | None = None,
    is_active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List all hotel properties with optional filters."""
    q = select(Property)
    if city:
        q = q.where(func.lower(Property.city) == city.lower())
    if is_active is not None:
        q = q.where(Property.is_active == is_active)
    q = q.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("", response_model=PropertyRead, status_code=201)
async def create_property(data: PropertyCreate, db: AsyncSession = Depends(get_db)):
    """Register a new hotel property."""
    prop = Property(**data.model_dump())
    db.add(prop)
    await db.flush()
    await db.refresh(prop)
    return prop


@router.get("/{property_id}", response_model=PropertyRead)
async def get_property(property_id: str, db: AsyncSession = Depends(get_db)):
    """Get a property by ID."""
    try:
        pid = uuid.UUID(property_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid property ID format")
    prop = await db.get(Property, pid)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return prop


@router.patch("/{property_id}", response_model=PropertyRead)
async def update_property(property_id: str, data: PropertyUpdate, db: AsyncSession = Depends(get_db)):
    """Update a property."""
    try:
        pid = uuid.UUID(property_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid property ID format")
    prop = await db.get(Property, pid)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(prop, field, value)
    prop.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(prop)
    return prop


@router.get("/{property_id}/dashboard")
async def property_dashboard(property_id: str, db: AsyncSession = Depends(get_db)):
    """Get the full dashboard view for a property."""
    try:
        pid = uuid.UUID(property_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid property ID format")
    prop = await db.get(Property, pid)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    from app.models.signal import Signal
    sig_result = await db.execute(
        select(Signal).where(func.lower(Signal.city) == prop.city.lower()).limit(100)
    )
    signals = sig_result.scalars().all()
    signals_data = [
        {
            "title": s.title,
            "category": s.category.value,
            "city": s.city,
            "event_start_date": s.event_start_date.isoformat() if s.event_start_date else None,
            "event_end_date": s.event_end_date.isoformat() if s.event_end_date else None,
            "expected_impact_pct": s.expected_impact_pct,
            "confidence": s.confidence,
            "signal_strength": s.signal_strength,
        }
        for s in signals
    ]

    forecast = await forecast_service.generate_forecast(
        property_id=property_id,
        city=prop.city,
        bookings_data=[],
        signals_data=signals_data,
        total_rooms=prop.total_rooms,
    )

    return {
        "property": PropertyRead.model_validate(prop).model_dump(),
        "forecast": forecast,
        "alerts": forecast.get("surge_alerts", []),
        "signal_summary": {
            "city": prop.city,
            "total_signals": len(signals),
            "by_category": {},
        },
    }


@router.post("/{property_id}/generate-forecast")
async def generate_property_forecast(property_id: str, db: AsyncSession = Depends(get_db)):
    """Run the ML pipeline and persist a new forecast for this property."""
    from app.models.signal import Signal
    from app.models.forecast import Forecast, ForecastAction, ForecastSignalLink, ConfidenceLevel, ActionCategory

    try:
        pid = uuid.UUID(property_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid property ID format")
    prop = await db.get(Property, pid)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    sig_result = await db.execute(
        select(Signal).where(func.lower(Signal.city) == prop.city.lower()).limit(200)
    )
    signals = sig_result.scalars().all()
    signals_data = [
        {
            "title": s.title,
            "category": s.category.value,
            "city": s.city,
            "event_start_date": s.event_start_date.isoformat() if s.event_start_date else None,
            "event_end_date": s.event_end_date.isoformat() if s.event_end_date else None,
            "expected_impact_pct": s.expected_impact_pct,
            "confidence": s.confidence,
            "signal_strength": s.signal_strength,
        }
        for s in signals
    ]

    result = await forecast_service.generate_forecast(
        property_id=property_id,
        city=prop.city,
        bookings_data=[],
        signals_data=signals_data,
        total_rooms=prop.total_rooms,
    )

    saved_ids = []
    for alert in result.get("surge_alerts", []):
        tw = alert["timing_window"]
        fc = Forecast(
            property_id=pid,
            spike_summary=alert["spike_summary"],
            confidence_level=ConfidenceLevel(alert["confidence_level"]),
            confidence_pct=alert["confidence_pct"],
            predicted_start=datetime.fromisoformat(tw["start"]),
            predicted_peak=datetime.fromisoformat(tw["peak"]),
            predicted_end=datetime.fromisoformat(tw["end"]),
            lead_time_days=tw["lead_time_days"],
            expected_occupancy_lift_pct=alert["expected_occupancy_lift_pct"],
            expected_occupancy_peak_pct=alert["expected_occupancy_peak_pct"],
            baseline_occupancy_pct=alert["baseline_occupancy_pct"],
            explanation=alert.get("explanation"),
            forecast_metadata={"cause_breakdown": alert.get("cause_breakdown", [])},
        )
        db.add(fc)
        await db.flush()

        for action_data in alert.get("recommended_actions", []):
            act = ForecastAction(
                forecast_id=fc.id,
                category=ActionCategory(action_data["category"]),
                action_text=action_data["action_text"],
                priority=action_data["priority"],
            )
            db.add(act)

        await db.flush()
        saved_ids.append(str(fc.id))

    return {
        "property_id": property_id,
        "forecasts_created": len(saved_ids),
        "forecast_ids": saved_ids,
        "pipeline_result": result,
    }
