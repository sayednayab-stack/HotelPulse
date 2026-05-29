"""City-level demand aggregation.

Combines scoring, anomaly detection, and impact estimation into a
per-city intelligence snapshot used by the API endpoints.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
from loguru import logger
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy.orm import joinedload

from app.models.signal import Signal
from app.models.forecast import Forecast
from app.models.property import Property
from app.intelligence.scorer import demand_scorer
from app.intelligence.anomaly import anomaly_detector
from app.intelligence.impact import impact_estimator


async def aggregate_city_intelligence(
    db: AsyncSession,
    city: str | None = None,
    days_ahead: int = 30,
    min_signals: int = 1,
) -> list[dict[str, Any]]:
    """Compute full intelligence snapshot for one or all cities.

    Args:
        db: Database session
        city: Specific city, or None for all cities
        days_ahead: Forecast horizon in days
        min_signals: Minimum signals for a city to be included

    Returns:
        List of city intelligence dicts sorted by demand score descending
    """
    now = datetime.utcnow()
    horizon = now + timedelta(days=days_ahead)

    # 1. Fetch all relevant signals
    q = select(Signal).where(
        Signal.detected_at >= now - timedelta(days=60),
        Signal.city.isnot(None),
    )
    if city:
        q = q.where(func.lower(Signal.city) == city.lower())
    result = await db.execute(q)
    signals = result.scalars().all()

    if not signals:
        return []

    # 2. Group by city
    city_signals: dict[str, list[Signal]] = defaultdict(list)
    for s in signals:
        city_signals[s.city].append(s)

    # 3. Get forecast data per city — join with Property to get city name
    forecast_q = (
        select(Forecast)
        .options(joinedload(Forecast.property))
        .where(
            Forecast.is_active == True,
            Forecast.predicted_start >= now,
            Forecast.predicted_start <= horizon,
        )
    )
    forecast_result = await db.execute(forecast_q)
    forecasts = forecast_result.unique().scalars().all()

    city_forecast_counts: dict[str, int] = defaultdict(int)
    for fc in forecasts:
        prop = fc.property
        if prop and prop.city:
            city_forecast_counts[prop.city.lower()] += 1

    # 4. Build intelligence per city
    results: list[dict[str, Any]] = []

    for c, sigs in city_signals.items():
        if len(sigs) < min_signals:
            continue

        # Compute signal metrics
        total_impact = sum(s.expected_impact_pct or 0.0 for s in sigs)
        confidences = [s.confidence for s in sigs if s.confidence is not None]
        avg_confidence = float(np.mean(confidences)) if confidences else None
        categories = list({s.category.value for s in sigs})
        category_count = len(categories)

        # Nearest future event
        future_events = [
            s for s in sigs
            if s.event_start_date and s.event_start_date >= now
        ]
        days_to_nearest = None
        nearest_event_title = None
        if future_events:
            nearest = min(future_events, key=lambda s: s.event_start_date)
            days_to_nearest = (nearest.event_start_date - now).days
            nearest_event_title = nearest.title

        # Daily signal counts and impacts (for anomaly detection)
        daily_counts: dict[date, int] = defaultdict(int)
        daily_impacts: dict[date, float] = defaultdict(float)
        daily_categories: dict[date, list[str]] = defaultdict(list)

        for s in sigs:
            day = s.detected_at.date()
            daily_counts[day] += 1
            daily_impacts[day] += s.expected_impact_pct or 0.0
            daily_categories[day].append(s.category.value)

        # Anomaly detection
        anomaly_result = anomaly_detector.detect(
            daily_counts=dict(daily_counts),
            daily_impacts=dict(daily_impacts),
            daily_categories=dict(daily_categories),
        )

        # Demand score
        score_result = demand_scorer.score_city(
            signal_count=len(sigs),
            cumulative_impact=total_impact,
            avg_confidence=avg_confidence,
            days_to_nearest_event=days_to_nearest,
            category_count=category_count,
            anomaly_detected=anomaly_result["has_anomaly"],
        )

        # Trend velocity (compare to historical average)
        # Use a simple heuristic: average score over past period vs current
        historical_scores = [
            demand_scorer.score_city(
                signal_count=daily_counts.get(d, 0),
                cumulative_impact=daily_impacts.get(d, 0),
                avg_confidence=avg_confidence,
                days_to_nearest_event=None,
                category_count=len(set(daily_categories.get(d, []))),
            )["raw_score"]
            for d in sorted(daily_counts.keys())[-14:]  # last 14 days
        ]
        trend = demand_scorer.trend_velocity(
            current_score=score_result["raw_score"],
            previous_scores=historical_scores,
        )

        # Impact estimates (using defaults — property-specific on detail page)
        revenue_impact = impact_estimator.revenue(
            occupancy_lift_pct=score_result["raw_score"] * 0.3,  # scale score to impact
            surge_duration_days=7,
        )

        results.append({
            "city": c,
            "demand_score": score_result["raw_score"],
            "severity": score_result["severity"],
            "components": score_result["components"],
            "signal_count": len(sigs),
            "avg_impact_pct": round(total_impact / len(sigs), 1) if sigs else 0.0,
            "total_impact_pct": round(total_impact, 1),
            "top_categories": sorted(
                [(cat, sum(1 for s in sigs if s.category.value == cat)) for cat in categories],
                key=lambda x: -x[1],
            )[:3],
            "nearest_event": nearest_event_title,
            "days_to_nearest_event": days_to_nearest,
            "anomaly": {
                "has_anomaly": anomaly_result["has_anomaly"],
                "severity": anomaly_result["severity"],
                "summary": anomaly_result["summary"],
                "details": anomaly_result["anomalies"][:3],
            },
            "trend": trend,
            "revenue_impact": revenue_impact,
            "forecast_count": city_forecast_counts.get(c.lower(), 0),
        })

    # Sort by demand score descending
    results.sort(key=lambda r: -r["demand_score"])
    return results


async def get_city_detail(
    db: AsyncSession,
    city: str,
    days_ahead: int = 30,
) -> dict[str, Any] | None:
    """Get detailed intelligence for a single city."""
    cities = await aggregate_city_intelligence(
        db, city=city, days_ahead=days_ahead
    )
    if not cities:
        return None
    return cities[0]


# ── Singleton ─────────────────────────────────────────────────────────────


class CityAggregator:
    """Aggregates city-level demand intelligence."""

    async def all_cities(
        self,
        db: AsyncSession,
        days_ahead: int = 30,
        min_signals: int = 1,
    ) -> list[dict[str, Any]]:
        return await aggregate_city_intelligence(
            db, days_ahead=days_ahead, min_signals=min_signals
        )

    async def city_detail(
        self,
        db: AsyncSession,
        city: str,
        days_ahead: int = 30,
    ) -> dict[str, Any] | None:
        return await get_city_detail(db, city, days_ahead=days_ahead)


city_aggregator = CityAggregator()
