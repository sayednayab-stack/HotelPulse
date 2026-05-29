"""Composite demand scoring engine.

Computes a unified **Demand Intelligence Score (0–100)** per city by compositing
multiple signal dimensions into a single actionable metric.

Score formula:
    score = min(100, (
        density_weight × density_norm +
        impact_weight   × impact_norm +
        confidence_weight × confidence_norm +
        proximity_bonus +
        diversity_bonus
    ) × anomaly_multiplier)
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
from loguru import logger


# ── Tunable weights ───────────────────────────────────────────────────────

_DENSITY_WEIGHT = 0.25
_IMPACT_WEIGHT = 0.30
_CONFIDENCE_WEIGHT = 0.20
_PROXIMITY_BONUS_MAX = 10.0
_DIVERSITY_BONUS_MAX = 8.0
_ANOMALY_BOOST = 1.15
_ANOMALY_PENALTY = 0.85

# Severity thresholds
SEVERITY_THRESHOLDS: list[tuple[float, str]] = [
    (76, "critical"),
    (51, "high"),
    (26, "medium"),
    (0, "low"),
]


def _severity_label(score: float) -> str:
    for threshold, label in SEVERITY_THRESHOLDS:
        if score >= threshold:
            return label
    return "low"


# ── Scoring helpers ───────────────────────────────────────────────────────


def _normalize(value: float, max_val: float, floor: float = 0.0) -> float:
    """Normalize a value to 0–1 range, clamping at ``max_val``."""
    if max_val <= 0:
        return 0.0
    return min(1.0, max(floor, value / max_val))


def _compute_density_score(signal_count: int, max_expected: int = 30) -> float:
    """More signals → higher density score, up to ``max_expected``."""
    return _normalize(float(signal_count), float(max_expected))


def _compute_impact_score(cumulative_impact: float, max_impact: float = 100.0) -> float:
    """Normalised cumulative impact."""
    return _normalize(cumulative_impact, max_impact)


def _compute_confidence_score(avg_confidence: float | None) -> float:
    """Average signal confidence mapped to 0–1."""
    if avg_confidence is None or avg_confidence <= 0:
        return 0.0
    return min(1.0, avg_confidence)


def _compute_proximity_bonus(days_to_nearest: int | None) -> float:
    """Events closer than 14 days get a proximity bonus.

    Bonus decays linearly: 14d → +0, 1d → +_PROXIMITY_BONUS_MAX.
    """
    if days_to_nearest is None or days_to_nearest > 14:
        return 0.0
    return _PROXIMITY_BONUS_MAX * (1.0 - days_to_nearest / 14.0)


def _compute_diversity_bonus(category_count: int, max_categories: int = 6) -> float:
    """More diverse signal categories → higher bonus."""
    if category_count <= 1:
        return 0.0
    ratio = min(1.0, category_count / max_categories)
    return _DIVERSITY_BONUS_MAX * ratio


# ── Public scoring API ─────────────────────────────────────────────────────


def compute_city_demand_score(
    signal_count: int,
    cumulative_impact: float,
    avg_confidence: float | None,
    days_to_nearest_event: int | None,
    category_count: int,
    anomaly_detected: bool = False,
) -> dict[str, Any]:
    """Compute the full Demand Intelligence Score for a single city.

    Returns:
        dict with keys:
          - raw_score (float 0–100)
          - severity (str)
          - components: density, impact, confidence, proximity, diversity
          - anomaly_boost (bool)
    """
    density = _compute_density_score(signal_count)
    impact = _compute_impact_score(cumulative_impact)
    confidence = _compute_confidence_score(avg_confidence)
    proximity = _compute_proximity_bonus(days_to_nearest_event)
    diversity = _compute_diversity_bonus(category_count)

    raw = (
        _DENSITY_WEIGHT * density * 100
        + _IMPACT_WEIGHT * impact * 100
        + _CONFIDENCE_WEIGHT * confidence * 100
        + proximity
        + diversity
    )

    # Anomaly multiplier
    anomaly_mult = _ANOMALY_BOOST if anomaly_detected else 1.0
    if anomaly_detected and raw < 30:
        anomaly_mult = _ANOMALY_PENALTY  # penalise low-confidence anomalies

    score = min(100.0, raw * anomaly_mult)

    return {
        "raw_score": round(score, 1),
        "severity": _severity_label(score),
        "components": {
            "density": round(density * 100, 1),
            "impact": round(impact * 100, 1),
            "confidence": round(confidence * 100, 1),
            "proximity_bonus": round(proximity, 1),
            "diversity_bonus": round(diversity, 1),
        },
        "anomaly_boost": anomaly_detected and anomaly_mult > 1.0,
    }


def compute_trend_velocity(
    current_score: float,
    previous_scores: list[float],
) -> str:
    """Determine if demand is accelerating, stable, or declining.

    Compares the current score against the recent average.
    """
    if not previous_scores:
        return "stable"

    recent_avg = np.mean(previous_scores)
    diff = current_score - recent_avg

    if diff > 5.0:
        return "rising"
    elif diff < -5.0:
        return "declining"
    return "stable"


# ── Singleton ─────────────────────────────────────────────────────────────


class DemandScorer:
    """High-level scorer that wraps the scoring functions."""

    def score_city(
        self,
        signal_count: int,
        cumulative_impact: float,
        avg_confidence: float | None,
        days_to_nearest_event: int | None,
        category_count: int,
        anomaly_detected: bool = False,
    ) -> dict[str, Any]:
        return compute_city_demand_score(
            signal_count=signal_count,
            cumulative_impact=cumulative_impact,
            avg_confidence=avg_confidence,
            days_to_nearest_event=days_to_nearest_event,
            category_count=category_count,
            anomaly_detected=anomaly_detected,
        )

    def trend_velocity(
        self, current_score: float, previous_scores: list[float]
    ) -> str:
        return compute_trend_velocity(current_score, previous_scores)


demand_scorer = DemandScorer()
