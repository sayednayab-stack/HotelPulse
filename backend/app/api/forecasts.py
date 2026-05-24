"""Forecast and prediction API endpoints."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.schemas.forecast import (
    ForecastCreate,
    ForecastRead,
    ForecastDetail,
    ForecastActionCreate,
    ForecastActionRead,
    ForecastListResponse,
)
from app.models.forecast import (
    Forecast, ForecastAction, ForecastSignalLink, ConfidenceLevel, ActionCategory
)
from app.models.signal import Signal
from app.services.forecast_service import forecast_service
from app.database import get_db

router = APIRouter(prefix="/forecasts", tags=["forecasts"])


@router.get("", response_model=ForecastListResponse)
async def list_forecasts(
    property_id: str | None = None,
    is_active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List forecasts with optional filters."""
    count_q = select(func.count(Forecast.id))
    q = select(Forecast)

    if property_id:
        try:
            pid = uuid.UUID(property_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid property_id format")
        q = q.where(Forecast.property_id == pid)
        count_q = count_q.where(Forecast.property_id == pid)
    if is_active is not None:
        q = q.where(Forecast.is_active == is_active)
        count_q = count_q.where(Forecast.is_active == is_active)

    total = (await db.execute(count_q)).scalar() or 0
    q = q.order_by(Forecast.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(q)
    items = result.scalars().all()

    return ForecastListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=ForecastRead, status_code=201)
async def create_forecast(data: ForecastCreate, db: AsyncSession = Depends(get_db)):
    """Create a new forecast record."""
    fc = Forecast(**data.model_dump(exclude={"actions", "signal_ids"}))
    db.add(fc)
    await db.flush()

    for action_data in data.actions:
        act = ForecastAction(forecast_id=fc.id, **action_data.model_dump())
        db.add(act)

    for sig_id in data.signal_ids:
        link = ForecastSignalLink(forecast_id=fc.id, signal_id=sig_id)
        db.add(link)

    await db.flush()
    await db.refresh(fc)
    return fc


@router.get("/actions/{action_id}", response_model=ForecastActionRead)
async def get_action(action_id: str, db: AsyncSession = Depends(get_db)):
    """Get a specific forecast action."""
    try:
        aid = uuid.UUID(action_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid action ID format")
    action = await db.get(ForecastAction, aid)
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    return action


@router.patch("/actions/{action_id}", response_model=ForecastActionRead)
async def update_action(action_id: str, is_completed: bool = True, db: AsyncSession = Depends(get_db)):
    """Mark a forecast action as completed or incomplete."""
    try:
        aid = uuid.UUID(action_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid action ID format")
    action = await db.get(ForecastAction, aid)
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    action.is_completed = is_completed
    await db.flush()
    await db.refresh(action)
    return action


@router.get("/{forecast_id}", response_model=ForecastDetail)
async def get_forecast(forecast_id: str, db: AsyncSession = Depends(get_db)):
    """Get full forecast detail with actions and signals."""
    try:
        fid = uuid.UUID(forecast_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid forecast ID format")
    fc = await db.get(Forecast, fid)
    if not fc:
        raise HTTPException(status_code=404, detail="Forecast not found")

    actions_result = await db.execute(
        select(ForecastAction).where(ForecastAction.forecast_id == fid)
    )
    actions = actions_result.scalars().all()

    links_result = await db.execute(
        select(ForecastSignalLink).where(ForecastSignalLink.forecast_id == fid)
    )
    signal_ids = [lnk.signal_id for lnk in links_result.scalars().all()]
    signals = []
    if signal_ids:
        sigs_result = await db.execute(select(Signal).where(Signal.id.in_(signal_ids)))
        signals = sigs_result.scalars().all()

    return ForecastDetail(
        forecast=ForecastRead.model_validate(fc),
        actions=[ForecastActionRead.model_validate(a) for a in actions],
        signals=signals,
    )


@router.post("/{forecast_id}/generate")
async def generate_forecast(forecast_id: str, db: AsyncSession = Depends(get_db)):
    """Re-run the ML pipeline for the property associated with an existing forecast."""
    from app.models.property import Property

    try:
        fid = uuid.UUID(forecast_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid forecast ID format")
    fc = await db.get(Forecast, fid)
    if not fc:
        raise HTTPException(status_code=404, detail="Forecast not found")

    prop = await db.get(Property, fc.property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found for this forecast")

    sig_result = await db.execute(
        select(Signal).where(func.lower(Signal.city) == prop.city.lower()).limit(200)
    )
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
        for s in sig_result.scalars().all()
    ]

    result = await forecast_service.generate_forecast(
        property_id=str(fc.property_id),
        city=prop.city,
        bookings_data=[],
        signals_data=signals_data,
        total_rooms=prop.total_rooms,
    )

    return {"forecast_id": forecast_id, "status": "complete", "pipeline_result": result}


@router.post("/{forecast_id}/acknowledge")
async def acknowledge_forecast(forecast_id: str, db: AsyncSession = Depends(get_db)):
    """Mark a forecast as acknowledged by the hotel team."""
    try:
        fid = uuid.UUID(forecast_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid forecast ID format")
    fc = await db.get(Forecast, fid)
    if not fc:
        raise HTTPException(status_code=404, detail="Forecast not found")
    fc.is_actioned = True
    fc.updated_at = datetime.utcnow()
    await db.flush()
    return {"status": "acknowledged", "forecast_id": forecast_id}


@router.get("/{forecast_id}/actions", response_model=list[ForecastActionRead])
async def get_forecast_actions(forecast_id: str, db: AsyncSession = Depends(get_db)):
    """Get all actions for a forecast."""
    try:
        fid = uuid.UUID(forecast_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid forecast ID format")
    fc = await db.get(Forecast, fid)
    if not fc:
        raise HTTPException(status_code=404, detail="Forecast not found")
    result = await db.execute(
        select(ForecastAction).where(ForecastAction.forecast_id == fid)
    )
    return result.scalars().all()
