"""Forecast Pydantic schemas."""

import uuid
from datetime import datetime
from pydantic import BaseModel, Field

from app.models.forecast import ConfidenceLevel, ActionCategory
from app.schemas.signal import SignalRead


class ForecastActionCreate(BaseModel):
    category: ActionCategory
    action_text: str
    priority: int = 1


class ForecastActionRead(BaseModel):
    id: uuid.UUID
    forecast_id: uuid.UUID
    category: ActionCategory
    action_text: str
    priority: int
    is_completed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ForecastCreate(BaseModel):
    property_id: uuid.UUID
    spike_summary: str
    confidence_level: ConfidenceLevel
    confidence_pct: float = Field(..., ge=0, le=100)
    predicted_start: datetime
    predicted_peak: datetime | None = None
    predicted_end: datetime
    lead_time_days: int
    expected_occupancy_lift_pct: float
    expected_occupancy_peak_pct: float
    baseline_occupancy_pct: float
    revpar_impact_estimate: float | None = None
    explanation: str | None = None
    forecast_metadata: dict | None = None
    actions: list[ForecastActionCreate] = []
    signal_ids: list[uuid.UUID] = []


class ForecastRead(BaseModel):
    id: uuid.UUID
    property_id: uuid.UUID
    spike_summary: str
    confidence_level: ConfidenceLevel
    confidence_pct: float
    predicted_start: datetime
    predicted_peak: datetime | None
    predicted_end: datetime
    lead_time_days: int
    expected_occupancy_lift_pct: float
    expected_occupancy_peak_pct: float
    baseline_occupancy_pct: float
    revpar_impact_estimate: float | None
    is_active: bool
    is_actioned: bool
    explanation: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ForecastDetail(BaseModel):
    """Full forecast detail with actions and linked signals."""
    forecast: ForecastRead
    actions: list[ForecastActionRead]
    signals: list[SignalRead]


class ForecastListResponse(BaseModel):
    items: list[ForecastRead]
    total: int
    page: int
    page_size: int
