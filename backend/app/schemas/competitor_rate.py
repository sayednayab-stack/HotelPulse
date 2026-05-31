"""CompetitorRate Pydantic schemas for OTA pricing data."""

import uuid
from datetime import date, datetime
from pydantic import BaseModel, Field


class CompetitorRateRead(BaseModel):
    id: uuid.UUID
    source: str
    hotel_name: str
    city: str
    room_type: str | None
    price: float
    currency: str
    availability_pct: float | None
    check_in_date: date
    check_out_date: date | None
    scraped_at: datetime
    raw_data: dict | None

    model_config = {"from_attributes": True}


class CompetitorRateSummary(BaseModel):
    city: str
    hotel_count: int
    avg_price: float
    min_price: float
    max_price: float
    avg_availability_pct: float | None
    week_over_week_change_pct: float | None
    scraped_at: datetime
