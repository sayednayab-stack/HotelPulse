"""Forecast and prediction API endpoints."""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.schemas.forecast import (
    ForecastCreate,
    ForecastRead,
    ForecastDetail,
    ForecastActionCreate,
    ForecastActionRead,
    ForecastListResponse,
)
from app.services.forecast_service import forecast_service

router = APIRouter(prefix="/forecasts", tags=["forecasts"])

# In-memory store for demo
_forecasts: dict[str, dict] = {}
_forecast_actions: dict[str, dict] = {}


@router.get("", response_model=ForecastListResponse)
async def list_forecasts(
    property_id: str | None = None,
    is_active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List forecasts with optional filters."""
    items = list(_forecasts.values())

    if property_id:
        items = [f for f in items if f["property_id"] == property_id]
    if is_active is not None:
        items = [f for f in items if f["is_active"] == is_active]

    total = len(items)
    paged = items[(page - 1) * page_size : page * page_size]

    return ForecastListResponse(
        items=paged,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=ForecastRead, status_code=201)
async def create_forecast(data: ForecastCreate):
    """Create a new forecast."""
    forecast = data.model_dump(exclude={"actions", "signal_ids"})
    forecast["id"] = str(uuid.uuid4())
    forecast["is_active"] = True
    forecast["is_actioned"] = False
    forecast["created_at"] = datetime.utcnow()
    forecast["updated_at"] = datetime.utcnow()

    # Store signal links (simplified)
    if data.signal_ids:
        forecast["signal_ids"] = [str(s) for s in data.signal_ids]

    _forecasts[forecast["id"]] = forecast

    # Create actions
    for i, action_data in enumerate(data.actions):
        action = action_data.model_dump()
        action["id"] = str(uuid.uuid4())
        action["forecast_id"] = forecast["id"]
        action["is_completed"] = False
        action["created_at"] = datetime.utcnow()
        _forecast_actions[action["id"]] = action

    return forecast


@router.get("/{forecast_id}", response_model=ForecastDetail)
async def get_forecast(forecast_id: str):
    """Get full forecast detail with actions and signals."""
    forecast = _forecasts.get(forecast_id)
    if not forecast:
        raise HTTPException(status_code=404, detail="Forecast not found")

    actions = [
        a for a in _forecast_actions.values()
        if a["forecast_id"] == forecast_id
    ]

    return ForecastDetail(
        forecast=ForecastRead(**forecast),
        actions=[ForecastActionRead(**a) for a in actions],
        signals=[],
    )


@router.post("/{forecast_id}/generate")
async def generate_forecast(forecast_id: str):
    """Trigger the ML pipeline to generate a forecast for a property."""
    # In production, this would run the full ML pipeline
    # For now, returns a template confirmation
    return {
        "forecast_id": forecast_id,
        "status": "generating",
        "message": "Forecast generation initiated. Results will be available shortly.",
    }


@router.post("/{forecast_id}/acknowledge")
async def acknowledge_forecast(forecast_id: str):
    """Mark a forecast as acknowledged by the hotel team."""
    forecast = _forecasts.get(forecast_id)
    if not forecast:
        raise HTTPException(status_code=404, detail="Forecast not found")

    forecast["is_actioned"] = True
    forecast["updated_at"] = datetime.utcnow()
    _forecasts[forecast_id] = forecast

    return {"status": "acknowledged", "forecast_id": forecast_id}


@router.patch("/actions/{action_id}", response_model=ForecastActionRead)
async def update_action(action_id: str, is_completed: bool = True):
    """Mark a forecast action as completed."""
    action = _forecast_actions.get(action_id)
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")

    action["is_completed"] = is_completed
    _forecast_actions[action_id] = action

    return ForecastActionRead(**action)


@router.get("/{forecast_id}/actions", response_model=list[ForecastActionRead])
async def get_forecast_actions(forecast_id: str):
    """Get all actions for a forecast."""
    forecast = _forecasts.get(forecast_id)
    if not forecast:
        raise HTTPException(status_code=404, detail="Forecast not found")

    actions = [
        a for a in _forecast_actions.values()
        if a["forecast_id"] == forecast_id
    ]
    return [ForecastActionRead(**a) for a in actions]
