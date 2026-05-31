"""ML Pipeline orchestrator — end-to-end prediction pipeline.

Coordinates:
1. Feature engineering (FeatureStore)
2. Demand forecasting (DemandForecaster)
3. Surge detection (SurgeDetector)
4. Explanation generation (ForecastExplainer)
5. Action recommendation generation
"""

from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
from loguru import logger

from app.config import settings
from app.ml.feature_store import FeatureStore, feature_store
from app.ml.models.demand_forecaster import DemandForecaster
from app.ml.models.surge_detector import SurgeDetector, SurgeAlert
from app.ml.models.lstm_forecaster import LSTMForecaster
from app.ml.explainer import explainer


class PredictionPipeline:
    """End-to-end prediction pipeline for HotelPulse.

    Uses XGBoost (DemandForecaster) as the primary model, with an
    optional LSTM deep learning model for time series forecasting.
    The LSTM is used when ``LSTM_ENABLED=true`` and TensorFlow is available.
    """

    def __init__(self):
        self.feature_store = feature_store
        self.forecaster = DemandForecaster()
        self.lstm_forecaster = LSTMForecaster() if settings.LSTM_ENABLED else None
        self.surge_detector = SurgeDetector(
            surge_threshold_pct=settings.SURGE_THRESHOLD_PCT
        )

    async def run_forecast(
        self,
        property_id: str,
        city: str,
        bookings_df: pd.DataFrame,
        signals_df: pd.DataFrame,
        total_rooms: int = 100,
        baseline_occupancy: float | None = None,
        horizon_days: int | None = None,
    ) -> dict[str, Any]:
        """Run the full prediction pipeline for a property.

        Args:
            property_id: Target property UUID
            city: Property city
            bookings_df: Historical booking data
            signals_df: Active demand signals
            total_rooms: Total rooms at property
            baseline_occupancy: Override baseline (default: from settings)
            horizon_days: Forecast horizon (default: from settings)

        Returns:
            Dict with forecast results, surges, alerts, and actions
        """
        horizon = horizon_days or settings.FORECAST_HORIZON_DAYS
        baseline = baseline_occupancy or settings.BASELINE_OCCUPANCY_PCT
        today = date.today()

        logger.info(f"Running forecast for {property_id} ({city}), {horizon}-day horizon")

        # 1. Build features
        occ_features = self.feature_store.build_occupancy_features(
            bookings_df, property_id, lookback_days=365
        )
        sig_features = self.feature_store.build_signal_features(
            signals_df, city, today, horizon
        )
        cal_features = self.feature_store.build_calendar_features(today, horizon)
        combined_features = self.feature_store.combine_features(
            occ_features, sig_features, cal_features
        )

        # 2. Train / load model (using recent data)
        if not occ_features.empty:
            target_col = "occupancy_pct"
            if target_col in occ_features.columns:
                target = occ_features[target_col].dropna()
                feature_cols = [c for c in occ_features.columns if c not in ["occupancy_pct", "check_in_date", "property_id"]]
                train_features = occ_features[feature_cols].dropna()
                # Align
                min_len = min(len(train_features), len(target))
                if min_len > 30:
                    self.forecaster.train(
                        train_features.iloc[-min_len:],
                        target.iloc[-min_len:],
                    )

                # Train LSTM model if enabled
                if self.lstm_forecaster is not None:
                    lstm_df = occ_features[[target_col]].copy()
                    # Add trend_score from signal features
                    if not sig_features.empty:
                        lstm_df["trend_score"] = sig_features.get(
                            "aggregated_signal_strength", 0
                        ).reindex(lstm_df.index, fill_value=0)
                        lstm_df["event_flag"] = sig_features.get(
                            "signal_count", 0
                        ).reindex(lstm_df.index, fill_value=0).clip(0, 1).astype(float)
                    else:
                        lstm_df["trend_score"] = 0
                        lstm_df["event_flag"] = 0
                    # Add calendar features (ensure datetime index)
                    if not isinstance(lstm_df.index, pd.DatetimeIndex):
                        lstm_df.index = pd.to_datetime(lstm_df.index)
                    lstm_df["dow"] = lstm_df.index.dayofweek
                    lstm_df["month"] = lstm_df.index.month
                    self.lstm_forecaster.train(lstm_df)

        # 3. Generate predictions (prefer LSTM for time series when enabled)
        if self.lstm_forecaster is not None and self.lstm_forecaster.load():
            # Build LSTM-specific features: 30-day window of [occupancy, trend_score, event_flag]
            lstm_features = combined_features.copy()
            # Add trend score column if signals data is available
            if not sig_features.empty and "trend_score" not in lstm_features.columns:
                lstm_features["trend_score"] = sig_features.get(
                    "aggregated_signal_strength", 0
                ).reindex(lstm_features.index, fill_value=0)
            if "event_flag" not in lstm_features.columns:
                lstm_features["event_flag"] = sig_features.get(
                    "signal_count", 0
                ).reindex(lstm_features.index, fill_value=0).clip(0, 1).astype(float)
            # Add day-of-week and month features
            lstm_features["dow"] = lstm_features.index.dayofweek
            lstm_features["month"] = lstm_features.index.month

            forecast_df = self.lstm_forecaster.predict(lstm_features, horizon)
            logger.info("LSTM forecast generated")
        else:
            forecast_df = self.forecaster.predict(combined_features, horizon)

        # 4. Detect surges
        surge_alerts = self.surge_detector.detect_surges(
            forecast_df=forecast_df,
            signals_df=signals_df,
            property_id=property_id,
            city=city,
            baseline_occupancy=baseline,
        )

        # 5. Generate actions and explanations for each surge
        results = []
        for alert in surge_alerts:
            actions = self._generate_actions(alert, city)
            explanation = await explainer.explain_forecast(
                spike_summary=alert.spike_summary,
                confidence_pct=alert.confidence_pct,
                confidence_reason=self._confidence_reason(alert),
                cause_breakdown=[
                    {"signal_name": f, "weight": "high", "details": ""}
                    for f in alert.contributing_factors
                ],
                timing_window={
                    "start": alert.predicted_start.isoformat(),
                    "peak": alert.predicted_peak.isoformat(),
                    "end": alert.predicted_end.isoformat(),
                    "lead_time_days": alert.lead_time_days,
                },
                actions=actions,
                city=city,
                property_name=f"Property {property_id[:8]}",
            )

            results.append({
                "spike_summary": alert.spike_summary,
                "confidence_level": alert.confidence_level,
                "confidence_pct": alert.confidence_pct,
                "confidence_reason": self._confidence_reason(alert),
                "timing_window": {
                    "start": alert.predicted_start.isoformat(),
                    "peak": alert.predicted_peak.isoformat(),
                    "end": alert.predicted_end.isoformat(),
                    "lead_time_days": alert.lead_time_days,
                },
                "expected_occupancy_lift_pct": alert.expected_occupancy_lift_pct,
                "expected_occupancy_peak_pct": alert.expected_occupancy_peak_pct,
                "baseline_occupancy_pct": alert.baseline_occupancy_pct,
                "cause_breakdown": [
                    {"signal_name": f, "weight": "high", "details": ""}
                    for f in alert.contributing_factors
                ],
                "recommended_actions": actions,
                "explanation": explanation,
            })

        # 6. Compute overall metrics
        avg_predicted = forecast_df["predicted_occupancy"].mean()
        max_predicted = forecast_df["predicted_occupancy"].max()

        return {
            "property_id": property_id,
            "city": city,
            "forecast_horizon_days": horizon,
            "baseline_occupancy_pct": baseline,
            "avg_predicted_occupancy": round(avg_predicted, 1),
            "peak_predicted_occupancy": round(max_predicted, 1),
            "forecast_timeseries": forecast_df.to_dict("records"),
            "surge_alerts": results,
            "surge_count": len(results),
            "generated_at": datetime.utcnow().isoformat(),
        }

    def _generate_actions(self, alert: SurgeAlert, city: str) -> list[dict]:
        """Generate recommended operational actions for a surge alert."""
        lift = alert.expected_occupancy_lift_pct
        peak = alert.expected_occupancy_peak_pct
        lead_time = alert.lead_time_days

        actions = [
            {
                "category": "pricing",
                "action_text": (
                    f"Increase standard room rates by 10-15% during surge period. "
                    f"Apply 20% premium on suites. Review BAR (Best Available Rate) daily."
                ),
                "priority": 1,
            },
            {
                "category": "staffing",
                "action_text": (
                    f"Add 2-3 front desk staff and 1-2 housekeeping teams per shift "
                    f"during {lift:.0f}% occupancy uplift. Reinforce concierge team."
                ),
                "priority": 2,
            },
            {
                "category": "inventory",
                "action_text": (
                    f"Unblock 5-10% of rooms currently held in maintenance inventory. "
                    f"Set overbooking buffer to 3-5% for standard categories."
                ),
                "priority": 3,
            },
            {
                "category": "supplies",
                "action_text": (
                    f"Pre-order 7-10 days of additional linen, toiletries, and F&B stock. "
                    f"Increase breakfast buffet capacity by 30%."
                ),
                "priority": 4,
            },
            {
                "category": "guest_service",
                "action_text": (
                    f"Prepare early check-in / late check-out templates. "
                    f"Arrange airport transfer partnerships. "
                    f"Create {city}-specific welcome kits with local attraction info."
                ),
                "priority": 5,
            },
        ]

        # Adjust for short lead time
        if lead_time < 7:
            actions[1]["action_text"] = (
                f"URGENT: Immediately schedule extra shifts for front desk and housekeeping. "
                f"Consider temporary staff from agencies. {lift:.0f}% surge hits in {lead_time} days."
            )

        return actions

    def _confidence_reason(self, alert: SurgeAlert) -> str:
        """Generate a brief confidence reason."""
        if alert.confidence_level == "high":
            return f"Strong signal correlation with {len(alert.contributing_factors)} confirmed events"
        elif alert.confidence_level == "medium":
            if alert.contributing_factors:
                return f"Multiple signals detected but historical data limited"
            return "Statistical anomaly detected, no verified triggers"
        else:
            return "Low signal confidence — recommend manual verification"


pipeline = PredictionPipeline()
