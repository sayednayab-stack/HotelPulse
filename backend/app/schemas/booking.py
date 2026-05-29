"""Pydantic schemas for booking insights and predictions."""

from __future__ import annotations

from datetime import date, datetime
from pydantic import BaseModel


class ChannelBreakdown(BaseModel):
    direct: int = 0
    ota: int = 0
    corporate: int = 0
    other: int = 0


class TravelerTypeBreakdown(BaseModel):
    leisure: int = 0
    business: int = 0
    group: int = 0


class BookingPrediction(BaseModel):
    """Daily booking prediction with channel and traveler breakdown."""

    date: str
    predicted_bookings: int
    predicted_revenue: float
    confidence_pct: float
    avg_rate: float
    channel_breakdown: ChannelBreakdown
    traveler_type_breakdown: TravelerTypeBreakdown
    occupancy_pct: float
    revpar: float


class BookingInsightResponse(BaseModel):
    """Aggregate booking insight for a period with daily predictions."""

    period_start: str
    period_end: str
    total_predicted_bookings: int
    total_predicted_revenue: float
    avg_occupancy_pct: float
    avg_revpar: float
    peak_date: str
    peak_occupancy_pct: float
    top_channel: str
    top_traveler_type: str
    signal_driven_lift_pct: float
    predictions: list[BookingPrediction]
    events_in_period: list[str] = []
    recommended_rate_adjustment: str = ""
    generated_at: datetime
    source: str = "live"
    total_hotel_rooms_in_period: int = 0
