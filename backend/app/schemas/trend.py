"""Trend Pydantic schemas for Google Trends data."""

import uuid
from datetime import date, datetime
from pydantic import BaseModel, Field


class TrendRead(BaseModel):
    id: uuid.UUID
    keyword: str
    city: str
    score: int = Field(..., ge=0, le=100)
    week_start: date
    is_rising: bool
    raw_data: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TrendListResponse(BaseModel):
    items: list[TrendRead]
    total: int
