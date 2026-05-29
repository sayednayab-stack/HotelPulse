"""Alert Pydantic schemas for HotelPulse."""

import uuid
from datetime import datetime
from pydantic import BaseModel, Field

from app.models.alert import AlertSeverity, AlertCategory


class AlertRead(BaseModel):
    """API response model for a single alert."""

    id: uuid.UUID
    signal_id: uuid.UUID | None
    forecast_id: uuid.UUID | None
    title: str
    description: str | None
    severity: AlertSeverity
    category: AlertCategory
    confidence_pct: float
    city: str | None
    state: str | None
    expected_impact_pct: float | None
    is_acknowledged: bool
    acknowledged_at: datetime | None
    generated_at: datetime
    expires_at: datetime | None
    extra_data: dict | None

    model_config = {"from_attributes": True}


class AlertListResponse(BaseModel):
    """Paginated alert list response."""

    items: list[AlertRead]
    total: int
    page: int
    page_size: int


class AlertStats(BaseModel):
    """Aggregate alert statistics."""

    total_active: int
    by_severity: dict[str, int]
    by_category: dict[str, int]
    by_city: dict[str, int]
    acknowledged_today: int
    critical_count: int


class AlertGenerateResponse(BaseModel):
    """Response after triggering alert generation."""

    alerts_generated: int
    alerts_active: int
    total_active: int
