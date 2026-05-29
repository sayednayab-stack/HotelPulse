"""Booking predictions API endpoint.

Provides:
- ``GET /bookings/insights`` — aggregated booking predictions for the next N days

All business logic lives in this router (no separate service layer).
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models.property import Booking
from app.models.signal import Signal
from app.schemas.booking import (
    BookingInsightResponse,
    BookingPrediction,
    ChannelBreakdown,
    TravelerTypeBreakdown,
)

router = APIRouter(prefix="/bookings", tags=["bookings"])


_CHANNELS = ["direct", "ota", "corporate", "other"]
_CHANNEL_WEIGHTS = {"direct": 0.30, "ota": 0.42, "corporate": 0.20, "other": 0.08}
_TRAVELER_TYPES = ["leisure", "business", "group"]
_TRAVELER_WEIGHTS = {"leisure": 0.45, "business": 0.35, "group": 0.20}
_WEEKEND_DOW = {5, 6}  # Saturday, Sunday


@router.get("/insights", response_model=BookingInsightResponse)
async def booking_insights(
    days_ahead: int = Query(30, ge=1, le=90, description="Forecast horizon in days"),
    db: AsyncSession = Depends(get_db),
):
    """Get aggregated booking predictions for the forecast horizon.

    Uses:
    1. Historical booking records from the ``bookings`` table (if any exist)
       to compute baseline seasonal patterns, channel mix, and traveler breakdown.
    2. Active demand signals from the ``signals`` table to identify
       upcoming events and boost daily occupancy predictions accordingly.
    3. Falls back to signal-driven synthetic data when no bookings exist yet,
       so the UI always shows useful projections.

    Returns per-day ``predictions`` plus aggregate metrics
    (totals, peaks, recommended rate adjustments).
    """
    today = date.today()

    # ── 1. Gather historical booking patterns ──────────────────────
    historical_bookings = await _load_historical_bookings(db)

    # ── 2. Gather upcoming signals for the forecast period ─────────
    signals_data, events_list = await _load_upcoming_signals(db, today, days_ahead)

    # ── 3. Compute daily predictions ───────────────────────────────
    predictions = _compute_predictions(
        today, days_ahead, historical_bookings, signals_data,
    )

    # ── 4. Aggregate ───────────────────────────────────────────────
    total_bookings = sum(p.predicted_bookings for p in predictions)
    total_revenue = sum(p.predicted_revenue for p in predictions)
    avg_occ = round(
        sum(p.occupancy_pct for p in predictions) / len(predictions)
    )
    peak_prediction = max(predictions, key=lambda p: p.occupancy_pct)
    avg_rate = round(
        sum(p.avg_rate for p in predictions) / len(predictions)
    )
    avg_revpar = round(
        sum(p.revpar for p in predictions) / len(predictions)
    )

    # Top channel & traveler type (by aggregate counts)
    channel_totals = {
        ch: sum(
            getattr(p.channel_breakdown, ch, 0) for p in predictions
        ) for ch in _CHANNELS
    }
    traveler_totals = {
        tt: sum(
            getattr(p.traveler_type_breakdown, tt, 0) for p in predictions
        ) for tt in _TRAVELER_TYPES
    }
    top_channel = max(channel_totals, key=channel_totals.get)  # type: ignore[arg-type]
    top_traveler = max(traveler_totals, key=traveler_totals.get)  # type: ignore[arg-type]

    # Signal-driven lift (how much bookings increase due to events)
    base_daily = total_bookings / max(len(predictions), 1)
    event_days = [p for p in predictions if any(
        e in (_describe_signal_effect(s, p.date) or "")
        for s in signals_data
    )]
    event_avg = (
        sum(p.predicted_bookings for p in event_days) / len(event_days)
        if event_days else base_daily
    )
    lift_pct = round(
        max(0, (event_avg - base_daily) / base_daily * 100)
    ) if base_daily > 0 else 0

    # Rate recommendation
    rec = _build_rate_recommendation(predictions)

    return BookingInsightResponse(
        period_start=today.isoformat(),
        period_end=(today + timedelta(days=days_ahead)).isoformat(),
        total_predicted_bookings=total_bookings,
        total_predicted_revenue=round(total_revenue, 2),
        avg_occupancy_pct=avg_occ,
        avg_revpar=avg_revpar,
        peak_date=peak_prediction.date,
        peak_occupancy_pct=peak_prediction.occupancy_pct,
        top_channel=top_channel.capitalize(),
        top_traveler_type=top_traveler.capitalize(),
        signal_driven_lift_pct=lift_pct,
        predictions=predictions,
        events_in_period=events_list,
        recommended_rate_adjustment=rec,
        generated_at=datetime.utcnow(),
        source="live",
    )


# ── Internal helpers ─────────────────────────────────────────────────


async def _load_historical_bookings(db: AsyncSession) -> list[Booking]:
    """Load recent confirmed bookings from the DB for baseline patterns."""
    cutoff = datetime.utcnow() - timedelta(days=180)
    result = await db.execute(
        select(Booking).where(
            Booking.booking_date >= cutoff.date(),
            Booking.status.in_(["confirmed", "checked_in", "checked_out"]),
        ).limit(2000)
    )
    return list(result.scalars().all())


async def _load_upcoming_signals(
    db: AsyncSession,
    today: date,
    days_ahead: int,
) -> tuple[list[Signal], list[str]]:
    """Load signals in the forecast period for event-based demand boost."""
    end = today + timedelta(days=days_ahead)
    result = await db.execute(
        select(Signal).where(
            Signal.event_start_date >= today,
            Signal.event_start_date <= end,
            Signal.expected_impact_pct.isnot(None),
        ).order_by(Signal.event_start_date).limit(200)
    )
    signals = list(result.scalars().all())

    events = []
    seen: set[tuple] = set()
    for s in signals:
        city = s.city or "India"
        impact = s.expected_impact_pct or 0
        start = s.event_start_date.strftime("%b %d") if s.event_start_date else "TBD"
        key = (s.title, s.city, s.event_start_date)
        if key not in seen:
            seen.add(key)
            events.append(
                f"{s.title} ({city}, {start}) — "
                f"{'+' if impact >= 0 else ''}{impact:.0f}%"
            )
    return signals, events[:10]


def _compute_predictions(
    today: date,
    days_ahead: int,
    historical: list[Booking],
    signals: list[Signal],
) -> list[BookingPrediction]:
    """Generate daily booking predictions.

    Combines historical baseline (if available) with signal-driven lift.
    Falls back to synthetic-but-realistic projections when no history exists.
    """
    has_history = len(historical) >= 10
    if has_history:
        return _history_based_predictions(today, days_ahead, historical, signals)
    else:
        logger.info(
            f"Bookings table has {len(historical)} records "
            f"(< 10) — using signal-driven synthetic predictions"
        )
        return _signal_based_predictions(today, days_ahead, signals)


def _history_based_predictions(
    today: date,
    days_ahead: int,
    historical: list[Booking],
    signals: list[Signal],
) -> list[BookingPrediction]:
    """Predict using actual historical booking patterns + signal boosts."""
    # Compute per-day-of-week baseline averages
    dow_bookings: dict[int, list[int]] = {d: [] for d in range(7)}
    dow_rates: dict[int, list[float]] = {d: [] for d in range(7)}
    channel_dist: dict[str, float] = {"direct": 0, "ota": 0, "corporate": 0, "other": 0}
    traveler_dist: dict[str, float] = {"leisure": 0, "business": 0, "group": 0}
    total_rooms_est = 100  # default; could be refined via Property join
    total_weighted = 0

    for b in historical:
        dw = b.booking_date.weekday() if b.booking_date else 0
        if b.status in ("confirmed", "checked_in", "checked_out"):
            dow_bookings[dw].append(b.rooms or 1)
            if b.room_rate:
                dow_rates[dw].append(b.room_rate)
        if b.booking_channel:
            ch = b.booking_channel.lower() if b.booking_channel else "other"
            if ch in channel_dist:
                channel_dist[ch] += 1
        if b.traveler_type:
            tt = b.traveler_type.lower()
            if tt in traveler_dist:
                traveler_dist[tt] += 1
        total_weighted += 1

    # Normalise channel & traveler distributions
    if total_weighted > 0:
        for ch in channel_dist:
            channel_dist[ch] /= max(total_weighted, 1)
        for tt in traveler_dist:
            traveler_dist[tt] /= max(total_weighted, 1)
    else:
        channel_dist = dict(_CHANNEL_WEIGHTS)
        traveler_dist = dict(_TRAVELER_WEIGHTS)

    # Baseline daily rooms booked per DOW
    baseline_daily: dict[int, float] = {}
    for dw in range(7):
        vals = dow_bookings[dw]
        baseline_daily[dw] = round(sum(vals) / len(vals)) if vals else 18

    # Derive total rooms from max observed daily bookings
    all_vals = [v for vals in dow_bookings.values() for v in vals]
    observed_max = max(all_vals) if all_vals else 40
    total_rooms_est = max(observed_max * 3, 100)

    # Signal lookup by month/day for impact
    signal_map = _build_signal_map(signals)

    predictions: list[BookingPrediction] = []
    for i in range(days_ahead):
        d = today + timedelta(days=i)
        dw = d.weekday()
        is_weekend = dw in _WEEKEND_DOW
        base_bookings = baseline_daily.get(dw, 18)

        # Signal boost
        sig_boost = _get_signal_boost(signal_map, d)
        boosted = max(1, round(base_bookings * (1 + sig_boost)))

        # Rate
        rates = dow_rates.get(dw, [])
        base_rate = (
            round(sum(rates) / len(rates)) if rates else
            (7200 + 800 if is_weekend or sig_boost > 0.15 else 5500)
        )
        rate = round(base_rate * (1 + sig_boost * 0.3))

        # Occupancy
        occupancy = min(99, round((boosted / max(total_rooms_est, 1)) * 100 * (1.5 if is_weekend else 1)))

        # Confidence: higher when we have more historical data
        confidence = min(95, 60 + len(historical) // 20)

        predictions.append(BookingPrediction(
            date=d.isoformat(),
            predicted_bookings=boosted,
            predicted_revenue=round(boosted * rate, 2),
            confidence_pct=confidence,
            avg_rate=rate,
            channel_breakdown=ChannelBreakdown(
                **{ch: max(1, round(boosted * channel_dist.get(ch, 0.25))) for ch in _CHANNELS}
            ),
            traveler_type_breakdown=TravelerTypeBreakdown(
                **{tt: max(1, round(boosted * traveler_dist.get(tt, 0.33))) for tt in _TRAVELER_TYPES}
            ),
            occupancy_pct=occupancy,
            revpar=round(rate * occupancy / 100),
        ))

    return predictions


def _signal_based_predictions(
    today: date,
    days_ahead: int,
    signals: list[Signal],
) -> list[BookingPrediction]:
    """Synthetic predictions driven solely by signal data.

    Used when the bookings table has too few records for a meaningful baseline.
    Each prediction is seeded from actual signal impacts, so the numbers
    genuinely reflect upcoming demand events.
    """
    total_rooms_est = 150  # average hotel size used for occupancy calc
    signal_map = _build_signal_map(signals)
    predictions: list[BookingPrediction] = []

    for i in range(days_ahead):
        d = today + timedelta(days=i)
        dw = d.weekday()
        is_weekend = dw in _WEEKEND_DOW

        sig_boost = _get_signal_boost(signal_map, d)
        day_of_month = d.day

        # Base: 40 rooms on weekdays, 55 on weekends (Indian hotel seasonality)
        base_bookings = 40 if not is_weekend else 55

        # Add a small seasonal component (higher at month start/end)
        season_factor = 1.0 + 0.08 * math.sin(day_of_month / 15 * math.pi)
        base_bookings = round(base_bookings * season_factor)

        # Apply signal-driven lift
        boosted = max(2, round(base_bookings * (1 + sig_boost)))

        # Rate: ₹5K base, higher on weekends and events
        base_rate = 5500 if not is_weekend else 7200
        rate = round(base_rate * (1 + sig_boost * 0.35))
        rate = round(rate / 100) * 100  # round to nearest 100

        occupancy = min(99, round((boosted / total_rooms_est) * 100))
        confidence = min(95, 65 + round(sig_boost * 40))
        revpar = round((rate * occupancy) / 100)

        # Channel mix — adjusted for event type
        ch = dict(_CHANNEL_WEIGHTS)
        if sig_boost > 0.15:
            # Events drive more OTA bookings
            ch["ota"] = min(0.55, ch["ota"] + 0.10)
            ch["direct"] = max(0.15, ch["direct"] - 0.05)
            ch["corporate"] = max(0.12, ch["corporate"] - 0.03)
            ch["other"] = max(0.05, ch["other"] - 0.02)
            # Renormalise
            total = sum(ch.values())
            ch = {k: v / total for k, v in ch.items()}

        predictions.append(BookingPrediction(
            date=d.isoformat(),
            predicted_bookings=boosted,
            predicted_revenue=round(boosted * rate, 2),
            confidence_pct=confidence,
            avg_rate=rate,
            channel_breakdown=ChannelBreakdown(
                **{k: max(1, round(boosted * v)) for k, v in ch.items()}
            ),
            traveler_type_breakdown=TravelerTypeBreakdown(
                leisure=max(1, round(boosted * 0.48)),
                business=max(1, round(boosted * 0.32)),
                group=max(1, round(boosted * 0.20)),
            ),
            occupancy_pct=occupancy,
            revpar=revpar,
        ))

    return predictions


def _build_signal_map(signals: list[Signal]) -> dict[str, float]:
    """Build a map of ``YYYY-MM-DD → total impact boost`` from signals."""
    smap: dict[str, float] = {}
    for s in signals:
        if s.event_start_date and s.expected_impact_pct:
            key = s.event_start_date.isoformat()
            boost = s.expected_impact_pct / 100.0
            # Spread impact over the event duration
            if s.event_end_date and s.event_end_date > s.event_start_date:
                duration = (s.event_end_date - s.event_start_date).days + 1
                boost_per_day = boost / max(duration, 1)
                for offset in range(min(duration, 7)):
                    day_key = (s.event_start_date + timedelta(days=offset)).isoformat()
                    smap[day_key] = smap.get(day_key, 0) + boost_per_day
            else:
                smap[key] = smap.get(key, 0) + boost
    # Cap total boost at 150% (absurd)
    return {k: min(v, 1.5) for k, v in smap.items()}


def _get_signal_boost(signal_map: dict[str, float], d: date) -> float:
    return signal_map.get(d.isoformat(), 0.0)


def _describe_signal_effect(signal: Signal, d: date) -> str | None:
    """Return a description of how a signal affects a given date, or None."""
    if not signal.event_start_date or not signal.expected_impact_pct:
        return None
    start = signal.event_start_date.date() if hasattr(signal.event_start_date, 'date') else signal.event_start_date
    end_date = signal.event_end_date.date() if signal.event_end_date and hasattr(signal.event_end_date, 'date') else start
    end = end_date if signal.event_end_date else start
    if isinstance(start, datetime):
        start = start.date()
    if isinstance(end, datetime):
        end = end.date()
    if start <= d <= end:
        return f"{signal.title} — +{signal.expected_impact_pct:.0f}%"
    return None


def _build_rate_recommendation(predictions: list[BookingPrediction]) -> str:
    """Generate a human-readable rate adjustment recommendation string."""
    peak_days = [p for p in predictions if p.occupancy_pct >= 80]
    high_days = [p for p in predictions if 65 <= p.occupancy_pct < 80]

    parts = []
    if peak_days:
        peak_str = ", ".join(
            p.date[-5:] for p in peak_days[:5]
        )
        parts.append(f"+{min(25, 10 + len(peak_days))}% for peak dates ({peak_str})")

    if high_days:
        high_str = ", ".join(
            p.date[-5:] for p in high_days[:3]
        )
        parts.append(f"+{8 + len(high_days) // 3}% for elevated days ({high_str})")

    weekend_peak = sum(
        1 for p in predictions
        if p.occupancy_pct >= 75 and date.fromisoformat(p.date).weekday() in _WEEKEND_DOW
    )
    if weekend_peak >= 2:
        parts.append(f"+5% for weekends")

    if not parts:
        return "Standard rates recommended — no significant demand spikes detected."

    return " | ".join(parts)
