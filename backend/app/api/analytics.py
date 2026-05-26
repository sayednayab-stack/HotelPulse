"""Analytics and insights API endpoints."""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from app.database import get_db
from app.models.property import Property
from app.models.forecast import Forecast
from app.models.signal import Signal

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
async def portfolio_overview(db: AsyncSession = Depends(get_db)):
    """Get a high-level overview across all properties."""
    total_props = (await db.execute(select(func.count(Property.id)))).scalar() or 0
    active_forecasts = (await db.execute(
        select(func.count(Forecast.id)).where(Forecast.is_active == True)
    )).scalar() or 0
    total_signals = (await db.execute(select(func.count(Signal.id)))).scalar() or 0
    props_with_alerts = (await db.execute(
        select(func.count(func.distinct(Forecast.property_id))).where(Forecast.is_active == True)
    )).scalar() or 0
    avg_conf_row = (await db.execute(
        select(func.avg(Forecast.confidence_pct)).where(Forecast.is_active == True)
    )).scalar()

    city_counts = await db.execute(
        select(Signal.city, func.count(Signal.id).label("cnt"))
        .where(Signal.city.is_not(None))
        .group_by(Signal.city)
        .order_by(desc("cnt"))
        .limit(5)
    )
    top_cities = [{"city": row.city, "signals": row.cnt} for row in city_counts]

    return {
        "total_properties": total_props,
        "active_forecasts": active_forecasts,
        "active_signals": total_signals,
        "properties_with_alerts": props_with_alerts,
        "avg_forecast_confidence": round(avg_conf_row, 1) if avg_conf_row else 0.0,
        "top_impact_cities": top_cities,
        "summary": (
            f"{total_props} properties tracked, {active_forecasts} active forecasts, "
            f"{total_signals} signals ingested."
        ) if total_props > 0 else "No data yet. Add properties and ingest signals to see analytics.",
    }


@router.get("/hotspots")
async def demand_hotspots(
    days_ahead: int = Query(30, ge=1, le=90),
    min_impact: float = Query(15.0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """Identify upcoming demand hotspots ranked by expected occupancy lift."""
    cutoff = datetime.utcnow() + timedelta(days=days_ahead)
    result = await db.execute(
        select(Forecast)
        .where(
            Forecast.is_active == True,
            Forecast.predicted_start <= cutoff,
            Forecast.expected_occupancy_lift_pct >= min_impact,
        )
        .order_by(desc(Forecast.expected_occupancy_lift_pct))
        .limit(20)
    )
    forecasts = result.scalars().all()

    hotspots = []
    for fc in forecasts:
        prop = await db.get(Property, fc.property_id)
        hotspots.append({
            "forecast_id": str(fc.id),
            "property_id": str(fc.property_id),
            "property_name": prop.name if prop else "Unknown",
            "city": prop.city if prop else "Unknown",
            "spike_summary": fc.spike_summary,
            "confidence_pct": fc.confidence_pct,
            "expected_lift_pct": fc.expected_occupancy_lift_pct,
            "predicted_start": fc.predicted_start.isoformat(),
            "lead_time_days": fc.lead_time_days,
        })

    return {
        "forecast_period_days": days_ahead,
        "hotspots": hotspots,
        "total_hotspots": len(hotspots),
        "generated_at": datetime.utcnow().isoformat(),
    }


@router.get("/trends")
async def demand_trends(
    city: str | None = None,
    days_back: int = Query(30, ge=7, le=365),
    db: AsyncSession = Depends(get_db),
):
    """Analyze historical demand trends for a city or portfolio."""
    cutoff = datetime.utcnow() - timedelta(days=days_back)
    city_filter = func.lower(Signal.city) == city.lower() if city else None

    cat_q = (
        select(Signal.category, func.count(Signal.id).label("cnt"))
        .where(Signal.detected_at >= cutoff)
        .group_by(Signal.category)
        .order_by(desc("cnt"))
    )
    total_q = select(func.count(Signal.id)).where(Signal.detected_at >= cutoff)
    if city_filter is not None:
        cat_q = cat_q.where(city_filter)
        total_q = total_q.where(city_filter)

    cat_rows = (await db.execute(cat_q)).all()
    total = (await db.execute(total_q)).scalar_one()

    top_signals = [(row.category.value, row.cnt) for row in cat_rows[:5]]

    return {
        "period_days": days_back,
        "city": city or "all",
        "avg_occupancy": None,
        "occupancy_trend": "stable",
        "peak_demand_days": [],
        "top_signals": [{"category": k, "count": v} for k, v in top_signals],
        "insights": [
            f"{total} demand signals detected in the last {days_back} days.",
            f"Top categories: {', '.join(k for k, _ in top_signals[:3]) or 'none yet'}.",
        ] if total else [
            "Add booking data to see occupancy trends.",
            "Connect signal sources to identify demand drivers.",
        ],
    }


@router.get("/performance")
async def prediction_performance(
    days_back: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    """Get prediction accuracy and action-rate metrics."""
    cutoff = datetime.utcnow() - timedelta(days=days_back)
    result = await db.execute(select(Forecast).where(Forecast.created_at >= cutoff))
    forecasts = result.scalars().all()
    total = len(forecasts)
    actioned = sum(1 for f in forecasts if f.is_actioned)
    avg_conf = (sum(f.confidence_pct for f in forecasts) / total) if total else None
    avg_lead = (sum(f.lead_time_days for f in forecasts) / total) if total else None

    return {
        "period_days": days_back,
        "mape": None,
        "avg_lead_time_days": round(avg_lead, 1) if avg_lead else None,
        "false_positive_rate": None,
        "avg_confidence_pct": round(avg_conf, 1) if avg_conf else None,
        "total_forecasts": total,
        "actioned_forecasts": actioned,
        "action_rate": round(actioned / total * 100, 1) if total else 0.0,
        "status": (
            f"{total} forecasts generated, {actioned} actioned "
            f"({round(actioned / total * 100, 1) if total else 0}% action rate)."
        ) if total else "Collecting data for performance metrics. Connect booking data for accuracy tracking.",
    }


@router.get("/signals/timeline")
async def signal_timeline(
    city: str | None = None,
    days_ahead: int = Query(30, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
):
    """Get a timeline of upcoming signals and events."""
    now = datetime.utcnow()
    cutoff = now + timedelta(days=days_ahead)
    q = select(Signal).where(
        Signal.event_start_date >= now,
        Signal.event_start_date <= cutoff,
    )
    if city:
        q = q.where(func.lower(Signal.city) == city.lower())
    q = q.order_by(Signal.event_start_date)
    result = await db.execute(q)
    signals = result.scalars().all()

    seen: set[tuple] = set()
    timeline = []
    for s in signals:
        key = (s.title, s.city, s.event_start_date)
        if key in seen:
            continue
        seen.add(key)
        timeline.append({
            "id": str(s.id),
            "title": s.title,
            "category": s.category.value,
            "city": s.city,
            "event_start_date": s.event_start_date.isoformat(),
            "event_end_date": s.event_end_date.isoformat() if s.event_end_date else None,
            "expected_impact_pct": s.expected_impact_pct,
            "confidence": s.confidence,
        })

    return {
        "city": city or "all",
        "timeline": timeline,
        "total_events": len(timeline),
        "next_event": timeline[0] if timeline else None,
    }
