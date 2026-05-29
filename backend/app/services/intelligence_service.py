"""Service layer — Signals Intelligence orchestration.

Combines the scorer, anomaly detector, impact estimator, and city
aggregator into a clean service interface for the API layer.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from loguru import logger
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.signal import Signal
from app.intelligence.scorer import demand_scorer
from app.intelligence.aggregator import city_aggregator
from app.intelligence.anomaly import anomaly_detector
from app.intelligence.impact import impact_estimator


class IntelligenceService:
    """Business logic for Signals Intelligence operations."""

    async def get_heatmap(
        self,
        db: AsyncSession,
        days_ahead: int = 30,
        min_signals: int = 1,
    ) -> dict[str, Any]:
        """Get city demand heatmap — all cities ranked by demand score."""
        cities = await city_aggregator.all_cities(
            db, days_ahead=days_ahead, min_signals=min_signals
        )
        return {
            "cities": cities,
            "total_cities": len(cities),
            "generated_at": datetime.utcnow(),
        }

    async def get_city_detail(
        self,
        db: AsyncSession,
        city: str,
        days_ahead: int = 30,
    ) -> dict[str, Any] | None:
        """Get detailed intelligence for a single city."""
        detail = await city_aggregator.city_detail(
            db, city=city, days_ahead=days_ahead
        )
        if not detail:
            return None

        # Enrich with additional detail
        now = datetime.utcnow()
        horizon = now + timedelta(days=days_ahead)

        # Fetch signals for timeline
        result = await db.execute(
            select(Signal)
            .where(
                func.lower(Signal.city) == city.lower(),
                Signal.event_start_date >= now,
                Signal.event_start_date <= horizon,
            )
            .order_by(Signal.event_start_date)
            .limit(50)
        )
        signals = result.scalars().all()

        signal_timeline = []
        top_signals = []
        seen_titles: set[str] = set()

        for s in signals:
            if s.title not in seen_titles:
                seen_titles.add(s.title)
                entry = {
                    "id": str(s.id),
                    "title": s.title,
                    "category": s.category.value,
                    "impact_pct": s.expected_impact_pct,
                    "confidence": s.confidence,
                    "event_start": s.event_start_date.isoformat() if s.event_start_date else None,
                    "url": s.url,
                }
                signal_timeline.append(entry)
                top_signals.append(entry)

        # Cap top_signals
        top_signals = sorted(
            top_signals,
            key=lambda x: -(x["impact_pct"] or 0),
        )[:5]

        # Generate insights
        insights = self._generate_insights(detail, signal_timeline)

        detail.update({
            "signal_timeline": signal_timeline,
            "top_signals": top_signals,
            "insights": insights,
        })
        return detail

    async def get_trends(
        self,
        db: AsyncSession,
        city: str | None = None,
        days_back: int = 30,
    ) -> dict[str, Any]:
        """Get trend analytics — demand score history and velocity."""
        now = datetime.utcnow()
        cutoff = now - timedelta(days=days_back)

        q = select(Signal).where(
            Signal.detected_at >= cutoff,
            Signal.city.isnot(None),
        )
        if city:
            q = q.where(func.lower(Signal.city) == city.lower())
        q = q.order_by(Signal.detected_at)
        result = await db.execute(q)
        signals = result.scalars().all()

        if not signals:
            return {
                "city": city or "all",
                "period_days": days_back,
                "trend_points": [],
                "trend_direction": "stable",
                "avg_score": 0.0,
                "peak_score": 0.0,
                "signal_velocity": 0.0,
                "insights": ["No signals found in the selected period."],
                "generated_at": datetime.utcnow(),
            }

        # Group by day
        from collections import defaultdict

        daily_signals: dict[date, list] = defaultdict(list)
        for s in signals:
            daily_signals[s.detected_at.date()].append(s)

        # Compute daily demand scores
        trend_points = []
        scores = []

        for d in sorted(daily_signals.keys()):
            sigs = daily_signals[d]
            total_impact = sum(s.expected_impact_pct or 0.0 for s in sigs)
            confs = [s.confidence for s in sigs if s.confidence is not None]
            avg_conf = sum(confs) / len(confs) if confs else None
            cats = len({s.category.value for s in sigs})

            score_result = demand_scorer.score_city(
                signal_count=len(sigs),
                cumulative_impact=total_impact,
                avg_confidence=avg_conf,
                days_to_nearest_event=None,
                category_count=cats,
            )
            scores.append(score_result["raw_score"])
            trend_points.append({
                "date": d.isoformat(),
                "demand_score": score_result["raw_score"],
                "signal_count": len(sigs),
                "severity": score_result["severity"],
            })

        # Trend direction
        trend_direction = demand_scorer.trend_velocity(
            current_score=scores[-1] if scores else 0,
            previous_scores=scores[:-1],
        )

        avg_score = sum(scores) / len(scores) if scores else 0.0
        peak_score = max(scores) if scores else 0.0
        signal_velocity = len(signals) / max(days_back, 1)

        insights = [
            f"{len(signals)} signals detected over {days_back} days.",
            f"Demand trend is {trend_direction} (avg score: {avg_score:.1f}).",
            f"Peak demand score: {peak_score:.1f}.",
        ]
        if peak_score > 70:
            insights.append("High demand alert — multiple cities showing elevated scores.")
        if trend_direction == "rising":
            insights.append("Demand is accelerating — prepare staffing and inventory.")

        return {
            "city": city or "all",
            "period_days": days_back,
            "trend_points": trend_points,
            "trend_direction": trend_direction,
            "avg_score": round(avg_score, 1),
            "peak_score": round(peak_score, 1),
            "signal_velocity": round(signal_velocity, 2),
            "insights": insights,
            "generated_at": datetime.utcnow(),
        }

    def _generate_insights(
        self,
        detail: dict[str, Any],
        timeline: list[dict],
    ) -> list[str]:
        """Generate human-readable insights from intelligence data."""
        insights = []
        score = detail.get("demand_score", 0)
        trend = detail.get("trend", "stable")
        city = detail.get("city", "this city")
        anomaly = detail.get("anomaly", {})

        # Score-based insights
        if score >= 70:
            insights.append(
                f"{city.title()} has a critical demand score of {score:.0f}. "
                "Immediate action recommended."
            )
        elif score >= 50:
            insights.append(
                f"{city.title()} shows high demand potential (score: {score:.0f}). "
                "Consider proactive pricing and staffing."
            )

        # Trend insights
        if trend == "rising":
            insights.append(f"Demand in {city.title()} is accelerating.")
        elif trend == "declining":
            insights.append(f"Demand in {city.title()} is declining — review rate strategy.")

        # Anomaly insights
        if anomaly.get("has_anomaly"):
            insights.append(
                f"Unusual signal pattern detected: {anomaly.get('summary', '')}"
            )

        # Timeline insights
        if len(timeline) >= 3:
            insights.append(
                f"{len(timeline)} upcoming events in the next 30 days."
            )

        if not insights:
            insights.append(
                f"{city.title()} demand is stable with no significant signals."
            )

        return insights


intelligence_service = IntelligenceService()
