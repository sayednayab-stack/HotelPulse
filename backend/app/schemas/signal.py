"""Signal/Event Pydantic schemas."""

import uuid
from datetime import datetime
from pydantic import BaseModel, Field

from app.models.signal import SignalCategory


class SignalSourceCreate(BaseModel):
    name: str = Field(..., max_length=100)
    source_type: str = Field(..., max_length=50)
    category: SignalCategory
    config: dict | None = None
    poll_interval_minutes: int = 60


class SignalSourceRead(BaseModel):
    id: uuid.UUID
    name: str
    source_type: str
    category: SignalCategory
    config: dict | None
    is_active: bool
    last_polled_at: datetime | None
    poll_interval_minutes: int
    created_at: datetime

    model_config = {"from_attributes": True}


class SignalCreate(BaseModel):
    source_id: uuid.UUID
    category: SignalCategory
    title: str = Field(..., max_length=300)
    description: str | None = None
    url: str | None = None
    city: str | None = None
    state: str | None = None
    country: str = "India"
    event_start_date: datetime | None = None
    event_end_date: datetime | None = None
    expected_impact_pct: float | None = None
    confidence: float | None = Field(None, ge=0, le=1)
    signal_strength: int | None = Field(None, ge=1, le=10)
    raw_data: dict | None = None


class SignalRead(BaseModel):
    id: uuid.UUID
    source_id: uuid.UUID
    category: SignalCategory
    title: str
    description: str | None
    url: str | None
    city: str | None
    state: str | None
    country: str
    event_start_date: datetime | None
    event_end_date: datetime | None
    detected_at: datetime
    expected_impact_pct: float | None
    confidence: float | None
    signal_strength: int | None
    raw_data: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}
