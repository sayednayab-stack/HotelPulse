"""SurgeDetector — identifies occupancy surges from forecast data.

Analyses predicted occupancy time-series and active demand signals
to detect significant upward anomalies (surges) that warrant
operational action from hotel management.
"""

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger


@dataclass
class SurgeAlert:
    """Data class representing a detected occupancy surge event."""

    spike_summary: str
    confidence_pct: float
    confidence_level: str  # "high", "medium", "low"
    predicted_start: date
    predicted_peak: date
    predicted_end: date
    lead_time_days: int
    expected_occupancy_lift_pct: float
    expected_occupancy_peak_pct: float
    baseline_occupancy_pct: float
    contributing_factors: list[str] = field(default_factory=list)


class SurgeDetector:
    """Detects occupancy surges from forecast time-series data.

    A surge is defined as a sustained period where predicted occupancy
    exceeds the baseline by at least ``surge_threshold_pct`` percentage points.
    """

    def __init__(self, surge_threshold_pct: float = 15.0):
        self.surge_threshold_pct = surge_threshold_pct

    def detect_surges(
        self,
        forecast_df: pd.DataFrame,
        signals_df: pd.DataFrame,
        property_id: str,
        city: str,
        baseline_occupancy: float = 65.0,
    ) -> list[SurgeAlert]:
        """Run surge detection on a forecast time-series.

        Args:
            forecast_df: DataFrame with 'predicted_occupancy' column (daily)
            signals_df: Active demand signals for the property's city
            property_id: Target property UUID
            city: City name for context
            baseline_occupancy: Normal occupancy baseline (%)

        Returns:
            List of SurgeAlert objects, one per detected surge window
        """
        if forecast_df.empty or "predicted_occupancy" not in forecast_df.columns:
            logger.info("No forecast data — no surges detected")
            return []

        predicted = forecast_df["predicted_occupancy"].values
        threshold = baseline_occupancy + self.surge_threshold_pct
        today = date.today()

        # Find contiguous periods above threshold
        above = predicted > threshold
        if not above.any():
            logger.info(f"No surges detected (max: {predicted.max():.1f}% vs threshold: {threshold:.1f}%)")
            return []

        # Cluster consecutive above-threshold days into surge windows
        surges: list[dict[str, Any]] = []
        in_surge = False
        start_idx = None

        for i, is_above in enumerate(above):
            if is_above and not in_surge:
                start_idx = i
                in_surge = True
            elif not is_above and in_surge:
                surges.append({"start": start_idx, "end": i - 1})
                in_surge = False
        if in_surge:
            surges.append({"start": start_idx, "end": len(above) - 1})

        # Build SurgeAlert for each surge window
        alerts: list[SurgeAlert] = []
        dates = forecast_df.index

        for surge in surges:
            start = surge["start"]
            end = surge["end"]
            window_vals = predicted[start : end + 1]
            peak_idx = np.argmax(window_vals)

            peak_date = dates[start + peak_idx]
            if isinstance(peak_date, pd.Timestamp):
                peak_date = peak_date.date()

            start_date = dates[start]
            if isinstance(start_date, pd.Timestamp):
                start_date = start_date.date()

            end_date = dates[end]
            if isinstance(end_date, pd.Timestamp):
                end_date = end_date.date()

            peak_occ = float(window_vals[peak_idx])
            avg_lift = float(np.mean(window_vals)) - baseline_occupancy
            lead_days = max(0, (start_date - today).days)

            # Determine confidence based on signal support
            factors = self._get_contributing_factors(signals_df, city, start_date, end_date)
            confidence_pct, confidence_level = self._compute_confidence(
                avg_lift, lead_days, len(factors),
            )

            summary = (
                f"Occupancy projected to surge to {peak_occ:.0f}% "
                f"({avg_lift:+.0f}pp lift vs baseline)"
            )
            if factors:
                summary += f" driven by {len(factors)} demand signal(s)"

            alerts.append(SurgeAlert(
                spike_summary=summary,
                confidence_pct=confidence_pct,
                confidence_level=confidence_level,
                predicted_start=start_date,
                predicted_peak=peak_date,
                predicted_end=end_date,
                lead_time_days=lead_days,
                expected_occupancy_lift_pct=round(avg_lift, 1),
                expected_occupancy_peak_pct=round(peak_occ, 1),
                baseline_occupancy_pct=baseline_occupancy,
                contributing_factors=factors,
            ))

        logger.info(
            f"Detected {len(alerts)} surge(s) for {city} "
            f"(baseline: {baseline_occupancy:.0f}%, threshold: {threshold:.0f}%)"
        )
        return alerts

    def _get_contributing_factors(
        self,
        signals_df: pd.DataFrame,
        city: str,
        surge_start: date,
        surge_end: date,
    ) -> list[str]:
        """Identify signals that overlap with the surge window."""
        if signals_df.empty:
            return []

        factors = []
        for _, row in signals_df.iterrows():
            sig_start = row.get("event_start_date")
            sig_end = row.get("event_end_date")

            # Parse dates — could be string, Timestamp, or NaN (float)
            sig_start = self._parse_date(sig_start)
            sig_end = self._parse_date(sig_end)

            # Check overlap (skip NaN values that couldn't be parsed)
            if sig_start is not None and sig_end is not None:
                if sig_start <= surge_end and sig_end >= surge_start:
                    title = row.get("title") or row.get("category", "Unknown signal")
                    factors.append(str(title)[:80])
            elif sig_start is not None and sig_start <= surge_end:
                title = row.get("title") or row.get("category", "Unknown signal")
                factors.append(str(title)[:80])

        return factors[:10]  # Cap at 10 factors

    @staticmethod
    def _parse_date(value: Any) -> date | None:
        """Parse a signal date value into a `date` or return None for NaN/invalid."""
        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value).date()
            except (ValueError, TypeError):
                return None
        if isinstance(value, pd.Timestamp):
            return value.date()
        if hasattr(value, "date"):
            return value.date()
        # NaN / NaT / float — treat as missing
        return None

    def _compute_confidence(
        self,
        avg_lift: float,
        lead_days: int,
        signal_count: int,
    ) -> tuple[float, str]:
        """Compute confidence percentage and level from heuristics.

        Returns:
            Tuple of (confidence_pct, confidence_level_string)
        """
        score = 50.0  # Base

        # Larger lifts = more confidence (diminishing returns)
        score += min(25, avg_lift * 1.5)

        # More signals = more confidence
        score += min(15, signal_count * 5)

        # Longer lead time = less confidence (more uncertainty)
        if lead_days > 14:
            score -= 10
        elif lead_days > 7:
            score -= 5
        elif lead_days <= 3:
            score += 5  # Short lead = more certainty

        score = max(0, min(99, score))

        if score >= 75:
            level = "high"
        elif score >= 45:
            level = "medium"
        else:
            level = "low"

        return round(score, 1), level
