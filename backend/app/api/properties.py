"""Property management API endpoints."""

import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.schemas.property import PropertyCreate, PropertyRead, PropertyUpdate
from app.services.forecast_service import forecast_service

router = APIRouter(prefix="/properties", tags=["properties"])

# In-memory store for demo (will be replaced with DB)
_properties: dict[str, dict] = {}


@router.get("", response_model=list[PropertyRead])
async def list_properties(
    city: str | None = None,
    is_active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List all hotel properties with optional filters."""
    items = list(_properties.values())

    if city:
        items = [p for p in items if p["city"].lower() == city.lower()]
    if is_active is not None:
        items = [p for p in items if p["is_active"] == is_active]

    return items[(page - 1) * page_size : page * page_size]


@router.post("", response_model=PropertyRead, status_code=201)
async def create_property(data: PropertyCreate):
    """Register a new hotel property."""
    prop = data.model_dump()
    prop["id"] = str(uuid.uuid4())
    prop["created_at"] = datetime.utcnow()
    prop["updated_at"] = datetime.utcnow()
    _properties[prop["id"]] = prop
    return prop


@router.get("/{property_id}", response_model=PropertyRead)
async def get_property(property_id: str):
    """Get a property by ID."""
    prop = _properties.get(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return prop


@router.patch("/{property_id}", response_model=PropertyRead)
async def update_property(property_id: str, data: PropertyUpdate):
    """Update a property."""
    prop = _properties.get(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    update_data = data.model_dump(exclude_unset=True)
    prop.update(update_data)
    prop["updated_at"] = datetime.utcnow()
    _properties[property_id] = prop
    return prop


@router.get("/{property_id}/dashboard")
async def property_dashboard(property_id: str):
    """Get the full dashboard view for a property."""
    prop = _properties.get(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    # Generate a sample forecast for demo
    forecast = await forecast_service.generate_forecast(
        property_id=property_id,
        city=prop["city"],
        bookings_data=[],
        signals_data=[],
        total_rooms=prop.get("total_rooms", 100),
    )

    return {
        "property": prop,
        "forecast": forecast,
        "alerts": forecast.get("surge_alerts", []),
        "signal_summary": {"city": prop["city"], "total_signals": 0, "by_category": {}},
    }
