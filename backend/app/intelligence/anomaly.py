"""Anomaly detection on demand signal patterns.

Uses lightweight statistical methods (Z-score, moving-average deviation,
and category-shift detection) that work immediately with existing data
without ML training.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any

import numpy as np
from loguru import logger


# ── Tunable thresholds ────────────────────────────────────────────────────

_Z_SCORE_THRESHOLD = 2.5  # signals > 2.5σ from mean → anomaly
_MA_WINDOW_DAYS = 7       # rolling window for moving-average deviation
_IMPACT_SPIKE_FACTOR = 2.0  # impact > 2× rolling avg → anomaly
_MIN_SAMPLES = 5           # minimum data points for meaningful stats


# ── Detection helpers ─────────────────────────────────────────────────────


def _detect_volume_anomalies(
    daily_counts: dict[date, int],
    lookback_days: int = 30,
) -> list[dict[str, Any]]:
    """Detect days where signal count deviates significantly from the mean.

    Uses Z-score on daily signal counts.
    """
    if len(daily_counts) < _MIN_SAMPLES:
        return []

    values = np.array(list(daily_counts.values()))
    mean = np.mean(values)
    std = np.std(values)

    if std < 0.5:
        return []  # too uniform to detect

    anomalies: list[dict[str, Any]] = []
    for d, count in daily_counts.items():
        z = (count - mean) / std
        if abs(z) >= _Z_SCORE_THRESHOLD:
            anomalies.append({
                "date": d.isoformat(),
                "type": "volume_spike" if z > 0 else "volume_drop",
                "signal_count": count,
                "z_score": round(float(z), 2),
                "mean": round(float(mean), 1),
                "std": round(float(std), 1),
                "severity": "high" if abs(z) > 3.5 else "medium",
            })

    return anomalies


def _detect_impact_anomalies(
    daily_impacts: dict[date, float],
) -> list[dict[str, Any]]:
    """Detect days where total impact is much higher than recent rolling avg."""
    dates = sorted(daily_impacts.keys())
    if len(dates) < _MA_WINDOW_DAYS + 1:
        return []

    anomalies: list[dict[str, Any]] = []
    for i in range(_MA_WINDOW_DAYS, len(dates)):
        d = dates[i]
        current = daily_impacts[d]
        window = [daily_impacts[dates[j]] for j in range(i - _MA_WINDOW_DAYS, i)]
        avg = np.mean(window)
        std = np.std(window)

        if std > 0 and current > avg + _IMPACT_SPIKE_FACTOR * std:
            anomalies.append({
                "date": d.isoformat(),
                "type": "impact_spike",
                "impact_pct": current,
                "rolling_avg": round(float(avg), 1),
                "rolling_std": round(float(std), 1),
                "severity": "high" if current > avg + 3 * std else "medium",
            })

    return anomalies


def _detect_category_shifts(
    daily_categories: dict[date, list[str]],
) -> list[dict[str, Any]]:
    """Detect abrupt shifts in signal category composition.

    Flags when a previously rare category suddenly dominates.
    """
    if len(daily_categories) < 3:
        return []

    # Build a rolling 7-day category profile
    dates = sorted(daily_categories.keys())
    anomalies: list[dict[str, Any]] = []

    for i in range(1, len(dates)):
        d = dates[i]
        today_cats = Counter(daily_categories[d])
        if not today_cats:
            continue

        # Historical categories (everything before today)
        hist_cats: Counter[str] = Counter()
        for j in range(i):
            hist_cats.update(daily_categories[dates[j]])

        total_hist = sum(hist_cats.values()) or 1

        for cat, count in today_cats.most_common(3):
            hist_ratio = hist_cats.get(cat, 0) / total_hist
            today_ratio = count / len(daily_categories[d])

            # A category making up >60% of today's signals that was <10% historically
            if today_ratio > 0.6 and hist_ratio < 0.1:
                anomalies.append({
                    "date": d.isoformat(),
                    "type": "category_shift",
                    "category": cat,
                    "today_ratio": round(today_ratio, 2),
                    "historical_ratio": round(hist_ratio, 2),
                    "severity": "medium",
                })

    return anomalies


# ── Public API ─────────────────────────────────────────────────────────────


def detect_all_anomalies(
    daily_counts: dict[date, int],
    daily_impacts: dict[date, float],
    daily_categories: dict[date, list[str]],
) -> dict[str, Any]:
    """Run all anomaly detectors and return combined results.

    Returns:
        dict with:
          - anomalies: list of all anomaly dicts
          - has_anomaly (bool): whether any anomaly was found
          - severity: max severity across all anomalies
          - summary: short human-readable string
    """
    anomalies: list[dict[str, Any]] = []

    try:
        anomalies.extend(_detect_volume_anomalies(daily_counts))
    except Exception as exc:
        logger.debug(f"Volume anomaly detection failed: {exc}")

    try:
        anomalies.extend(_detect_impact_anomalies(daily_impacts))
    except Exception as exc:
        logger.debug(f"Impact anomaly detection failed: {exc}")

    try:
        anomalies.extend(_detect_category_shifts(daily_categories))
    except Exception as exc:
        logger.debug(f"Category shift detection failed: {exc}")

    # Deduplicate by (date, type) — keep the highest severity
    seen: set[tuple[str, str]] = set()
    unique: list[dict[str, Any]] = []
    severity_order = {"high": 3, "medium": 2, "low": 1}
    for a in sorted(anomalies, key=lambda x: severity_order.get(x.get("severity", "low"), 0), reverse=True):
        key = (a["date"], a["type"])
        if key not in seen:
            seen.add(key)
            unique.append(a)

    max_severity = "low"
    if unique:
        severities = {a.get("severity", "low") for a in unique}
        if "high" in severities:
            max_severity = "high"
        elif "medium" in severities:
            max_severity = "medium"

    return {
        "anomalies": unique,
        "has_anomaly": len(unique) > 0,
        "severity": max_severity,
        "summary": (
            f"{len(unique)} anomaly pattern{'s' if len(unique) != 1 else ''} detected"
            if unique
            else "No anomalies detected"
        ),
    }


# ── Singleton ─────────────────────────────────────────────────────────────


class AnomalyDetector:
    """Detects anomalous patterns in demand signal data."""

    def detect(
        self,
        daily_counts: dict[date, int],
        daily_impacts: dict[date, float],
        daily_categories: dict[date, list[str]],
    ) -> dict[str, Any]:
        return detect_all_anomalies(daily_counts, daily_impacts, daily_categories)


anomaly_detector = AnomalyDetector()
