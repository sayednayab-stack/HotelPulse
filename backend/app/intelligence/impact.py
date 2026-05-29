"""Revenue and staffing impact estimation.

Translates demand intelligence metrics into dollar and staffing-hour
estimates that hotel managers can act on.
"""

from __future__ import annotations

from typing import Any


# ── Defaults (overridden by property data when available) ─────────────────

_DEFAULT_AVG_ROOM_RATE = 5000   # INR — typical Indian hotel
_DEFAULT_TOTAL_ROOMS = 100
_STAFF_PER_10_ROOMS = 1.5       # extra staff hours per 10 rooms per day
_REVPAR_LIFT_MULTIPLIER = 0.4   # % of occupancy lift × rate = RevPAR impact


def estimate_revenue_impact(
    occupancy_lift_pct: float,
    surge_duration_days: int,
    avg_room_rate: float | None = None,
    total_rooms: int | None = None,
    baseline_occupancy_pct: float = 65.0,
    occupancy_peak_pct: float | None = None,
) -> dict[str, Any]:
    """Estimate the revenue impact of a predicted demand surge.

    Args:
        occupancy_lift_pct: Expected occupancy increase over baseline (percentage points)
        surge_duration_days: Number of days the surge is expected to last
        avg_room_rate: Average daily rate in INR
        total_rooms: Total rooms at the property
        baseline_occupancy_pct: Normal occupancy %
        occupancy_peak_pct: Peak predicted occupancy % (optional)

    Returns:
        dict with revenue impact estimates
    """
    rate = avg_room_rate or _DEFAULT_AVG_ROOM_RATE
    rooms = total_rooms or _DEFAULT_TOTAL_ROOMS

    # Additional rooms sold per day due to surge
    extra_rooms_per_day = rooms * (occupancy_lift_pct / 100.0)
    total_extra_room_nights = extra_rooms_per_day * surge_duration_days

    # Base revenue impact (room revenue only)
    base_revenue = total_extra_room_nights * rate

    # RevPAR lift estimate
    revpar_lift = occupancy_lift_pct * _REVPAR_LIFT_MULTIPLIER

    # Peak RevPAR estimate
    peak_occupancy = occupancy_peak_pct or (baseline_occupancy_pct + occupancy_lift_pct)
    baseline_revpar = (baseline_occupancy_pct / 100.0) * rate
    peak_revpar = (peak_occupancy / 100.0) * rate * (1 + revpar_lift / 100.0)

    # Ancillary revenue estimate (F&B, spa, etc.) — approx 30% of room revenue
    ancillary_revenue = base_revenue * 0.30

    total_revenue = base_revenue + ancillary_revenue

    return {
        "additional_room_nights": round(total_extra_room_nights),
        "room_revenue_inr": round(base_revenue),
        "ancillary_revenue_inr": round(ancillary_revenue),
        "total_revenue_impact_inr": round(total_revenue),
        "revpar_lift_pct": round(revpar_lift, 1),
        "baseline_revpar_inr": round(baseline_revpar),
        "peak_revpar_inr": round(peak_revpar),
        "avg_room_rate_used": rate,
        "total_rooms_used": rooms,
    }


def estimate_staffing_impact(
    occupancy_lift_pct: float,
    surge_duration_days: int,
    total_rooms: int | None = None,
    current_occupancy_pct: float = 65.0,
) -> dict[str, Any]:
    """Estimate extra staffing hours needed for a demand surge.

    Covers front desk, housekeeping, concierge, and F&B.
    """
    rooms = total_rooms or _DEFAULT_TOTAL_ROOMS
    new_occupancy = current_occupancy_pct + occupancy_lift_pct
    extra_rooms_occupied = rooms * (occupancy_lift_pct / 100.0)

    # Staffing hours calculation
    # - Housekeeping: 0.5 hrs per extra room
    # - Front desk: 0.25 hrs per extra room
    # - F&B: 0.3 hrs per extra room
    # - Concierge: 0.15 hrs per extra room
    housekeeping_hrs = extra_rooms_occupied * 0.5
    front_desk_hrs = extra_rooms_occupied * 0.25
    fnb_hrs = extra_rooms_occupied * 0.3
    concierge_hrs = extra_rooms_occupied * 0.15

    total_daily_extra_hrs = housekeeping_hrs + front_desk_hrs + fnb_hrs + concierge_hrs
    total_extra_hrs = total_daily_extra_hrs * surge_duration_days

    # Additional staff heads needed (assuming 8-hour shifts)
    additional_staff_heads = max(1, round(total_daily_extra_hrs / 8))

    return {
        "total_extra_hours": round(total_extra_hrs),
        "daily_extra_hours": round(total_daily_extra_hrs, 1),
        "additional_staff_heads": additional_staff_heads,
        "breakdown": {
            "housekeeping_hrs": round(housekeeping_hrs * surge_duration_days),
            "front_desk_hrs": round(front_desk_hrs * surge_duration_days),
            "fnb_hrs": round(fnb_hrs * surge_duration_days),
            "concierge_hrs": round(concierge_hrs * surge_duration_days),
        },
        "surge_duration_days": surge_duration_days,
        "new_occupancy_pct": round(new_occupancy, 1),
    }


def estimate_pricing_impact(
    occupancy_lift_pct: float,
    avg_room_rate: float | None = None,
    market_demand_level: str = "medium",
) -> dict[str, Any]:
    """Recommend pricing adjustments based on demand surge.

    Args:
        occupancy_lift_pct: Expected occupancy increase
        avg_room_rate: Current average daily rate
        market_demand_level: low / medium / high (from intelligence score)

    Returns:
        dict with pricing recommendations
    """
    rate = avg_room_rate or _DEFAULT_AVG_ROOM_RATE

    # Pricing multiplier based on demand intensity
    multipliers = {
        "low": 1.0,
        "medium": 1.08,
        "high": 1.15,
        "critical": 1.25,
    }
    multiplier = multipliers.get(market_demand_level, 1.08)

    recommended_rate = rate * multiplier
    premium_rate = rate * (multiplier + 0.10)  # for suites/premium rooms

    return {
        "current_avg_rate_inr": rate,
        "recommended_avg_rate_inr": round(recommended_rate),
        "premium_rate_inr": round(premium_rate),
        "recommended_increase_pct": round((multiplier - 1) * 100, 1),
        "market_demand_level": market_demand_level,
        "suggested_action": (
            "Increase BAR and restrict discount rates"
            if multiplier >= 1.15
            else "Maintain current pricing with slight premium on high-demand dates"
        ),
    }


# ── Singleton ─────────────────────────────────────────────────────────────


class ImpactEstimator:
    """Estimates revenue, staffing, and pricing impact from demand signals."""

    def revenue(self, **kwargs) -> dict[str, Any]:
        return estimate_revenue_impact(**kwargs)

    def staffing(self, **kwargs) -> dict[str, Any]:
        return estimate_staffing_impact(**kwargs)

    def pricing(self, **kwargs) -> dict[str, Any]:
        return estimate_pricing_impact(**kwargs)


impact_estimator = ImpactEstimator()
