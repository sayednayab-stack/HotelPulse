"""MobilitySignal Pydantic schemas for Uber surge data."""

import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class MobilitySignalRead(BaseModel):
    id: uuid.UUID
    source: str
    city: str
    route_name: str
    surge_multiplier: float
    estimated_low_price: float | None
    estimated_high_price: float | None
    duration_seconds: int | None
    distance_km: float | None
    product_type: str | None
    fetched_at: datetime
    raw_data: dict | None

    model_config = {"from_attributes": True}
