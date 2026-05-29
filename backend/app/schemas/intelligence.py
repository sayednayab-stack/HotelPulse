"""Pydantic schemas for the Signals Intelligence module.

These define the API shapes returned by the intelligence endpoints.
"""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel


class ScoreComponents(BaseModel):
    """Breakdown of the composite demand score."""

    density: float
    impact: float
    confidence: float
    proximity_bonus: float
    diversity_bonus: float


class AnomalyDetail(BaseModel):
    """A single anomaly detection result."""

    date: str
    type: str
    severity: str
    signal_count: int | None = None
    z_score: float | None = None
    impact_pct: float | None = None
    category: str | None = None
    rolling_avg: float | None = None
    rolling_std: float | None = None


class AnomalyResult(BaseModel):
    """Anomaly detection summary."""

    has_anomaly: bool
    severity: str
    summary: str
    details: list[AnomalyDetail] = []


class RevenueImpact(BaseModel):
    """Revenue impact estimate from demand signals."""

    additional_room_nights: int
    room_revenue_inr: int
    ancillary_revenue_inr: int
    total_revenue_impact_inr: int
    revpar_lift_pct: float
    baseline_revpar_inr: float
    peak_revpar_inr: float
    avg_room_rate_used: float
    total_rooms_used: int


class CityIntelligence(BaseModel):
    """Full intelligence snapshot for a single city."""

    city: str
    demand_score: float
    severity: str
    components: ScoreComponents
    signal_count: int
    avg_impact_pct: float
    total_impact_pct: float
    top_categories: list[tuple[str, int]]
    nearest_event: str | None = None
    days_to_nearest_event: int | None = None
    anomaly: AnomalyResult
    trend: str  # rising / stable / declining
    revenue_impact: RevenueImpact
    forecast_count: int = 0


class HeatmapResponse(BaseModel):
    """Response for the city demand heatmap endpoint."""

    cities: list[CityIntelligence]
    total_cities: int
    generated_at: datetime


class CityDetailResponse(BaseModel):
    """Detailed intelligence for a single city."""

    city: str
    demand_score: float
    severity: str
    components: ScoreComponents
    signal_count: int
    avg_impact_pct: float
    total_impact_pct: float
    top_categories: list[tuple[str, int]]
    nearest_event: str | None = None
    days_to_nearest_event: int | None = None
    anomaly: AnomalyResult
    trend: str
    revenue_impact: RevenueImpact
    forecast_count: int = 0
    signal_timeline: list[dict] = []
    top_signals: list[dict] = []
    insights: list[str] = []


class TrendPoint(BaseModel):
    """A single point in the trend timeline."""

    date: str
    demand_score: float
    signal_count: int
    severity: str


class IntelligenceTrendsResponse(BaseModel):
    """Trend analytics over time."""

    city: str | None = None
    period_days: int
    trend_points: list[TrendPoint]
    trend_direction: str
    avg_score: float
    peak_score: float
    signal_velocity: float  # signals per day
    insights: list[str]
    generated_at: datetime
