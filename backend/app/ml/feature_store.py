"""Feature engineering module — transforms raw signals and bookings into ML features.

Produces feature vectors used by the demand forecaster and surge detector.
"""

from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger


class FeatureStore:
    """Engineers and stores features for demand forecasting.

    Features are categorised into:
    - Historical booking patterns (occupancy, ADR, lead time distributions)
    - Signal-derived features (event proximity, signal density, impact scores)
    - Calendar features (day of week, holiday flags, seasonality)
    - External features (weather, social media trends)
    """

    def __init__(self):
        self._feature_cache: dict[str, pd.DataFrame] = {}

    def build_occupancy_features(
        self,
        bookings_df: pd.DataFrame,
        property_id: str,
        lookback_days: int = 365,
    ) -> pd.DataFrame:
        """Build time-series occupancy features from historical bookings.

        Args:
            bookings_df: DataFrame with columns [check_in_date, rooms, status, property_id]
            property_id: Target property
            lookback_days: Days of history to include

        Returns:
            DataFrame with daily occupancy %, rolling averages, trends
        """
        if bookings_df.empty or "property_id" not in bookings_df.columns:
            logger.warning(f"No booking data for property {property_id}")
            return pd.DataFrame()

        prop_bookings = bookings_df[
            bookings_df["property_id"] == property_id
        ].copy()

        if prop_bookings.empty:
            logger.warning(f"No booking data for property {property_id}")
            return pd.DataFrame()

        # Daily occupancy aggregation
        prop_bookings["check_in_date"] = pd.to_datetime(prop_bookings["check_in_date"])
        daily = (
            prop_bookings.groupby("check_in_date")
            .agg(
                rooms_booked=("rooms", "sum"),
                booking_count=("id", "count"),
                avg_rate=("room_rate", "mean"),
            )
            .reset_index()
        )

        total_rooms = 100  # Will be overridden by actual property data
        daily["occupancy_pct"] = (daily["rooms_booked"] / total_rooms) * 100

        # Rolling features
        daily["occupancy_7d_ma"] = daily["occupancy_pct"].rolling(7).mean()
        daily["occupancy_30d_ma"] = daily["occupancy_pct"].rolling(30).mean()
        daily["occupancy_7d_std"] = daily["occupancy_pct"].rolling(7).std()
        daily["occupancy_trend"] = daily["occupancy_7d_ma"].diff()

        # Day-of-week features
        daily["dow"] = daily["check_in_date"].dt.dayofweek
        daily["is_weekend"] = daily["dow"].isin([5, 6]).astype(int)
        daily["month"] = daily["check_in_date"].dt.month
        daily["quarter"] = daily["check_in_date"].dt.quarter

        return daily

    def build_signal_features(
        self,
        signals_df: pd.DataFrame,
        city: str,
        forecast_date: date,
        horizon_days: int = 30,
    ) -> pd.DataFrame:
        """Build signal density and impact features for a city.

        Args:
            signals_df: DataFrame with signal events [event_start_date, category, expected_impact_pct, city]
            city: Target city
            forecast_date: Reference date
            horizon_days: Forecast horizon

        Returns:
            DataFrame with daily signal features over the horizon
        """
        if signals_df.empty or "city" not in signals_df.columns:
            return pd.DataFrame()

        city_signals = signals_df[signals_df["city"] == city].copy()

        if city_signals.empty:
            return pd.DataFrame()

        city_signals["event_start_date"] = pd.to_datetime(city_signals["event_start_date"], errors="coerce")
        city_signals["event_end_date"] = pd.to_datetime(city_signals["event_end_date"], errors="coerce")
        # Fill missing end dates with start date (single-day event)
        city_signals["event_end_date"] = city_signals["event_end_date"].fillna(city_signals["event_start_date"])

        # Signals with no dates are "evergreen" — active for the full forecast window
        horizon_start = pd.Timestamp(forecast_date)
        horizon_end = horizon_start + pd.Timedelta(days=horizon_days - 1)
        no_date_mask = city_signals["event_start_date"].isna()
        city_signals.loc[no_date_mask, "event_start_date"] = horizon_start
        city_signals.loc[no_date_mask, "event_end_date"] = horizon_end

        date_range = pd.date_range(forecast_date, periods=horizon_days)
        features = pd.DataFrame(index=date_range)
        features.index.name = "date"

        # Signal density (count of active signals per day)
        signal_counts = []
        total_impact = []
        for d in date_range:
            active = city_signals[
                (city_signals["event_start_date"] <= d) &
                (city_signals["event_end_date"] >= d)
            ]
            signal_counts.append(len(active))
            total_impact.append(active["expected_impact_pct"].sum() if not active.empty else 0)

        features["signal_density"] = signal_counts
        features["cumulative_impact"] = total_impact

        # Days to nearest event
        features["days_to_nearest_event"] = np.nan
        for i, d in enumerate(date_range):
            if not city_signals.empty:
                days_diff = (city_signals["event_start_date"] - d).dt.days
                positive_diffs = days_diff[days_diff >= 0]
                if not positive_diffs.empty:
                    features.loc[d, "days_to_nearest_event"] = positive_diffs.min()

        return features

    def build_calendar_features(self, start_date: date, periods: int) -> pd.DataFrame:
        """Generate calendar-based features (day-of-week, holidays, season)."""
        date_range = pd.date_range(start_date, periods=periods)
        cal = pd.DataFrame(index=date_range)
        cal.index.name = "date"

        cal["dow"] = cal.index.dayofweek
        cal["is_weekend"] = cal["dow"].isin([5, 6]).astype(int)
        cal["month"] = cal.index.month
        cal["quarter"] = cal.index.quarter
        cal["day_of_year"] = cal.index.dayofyear
        cal["is_month_start"] = cal.index.is_month_start.astype(int)
        cal["is_month_end"] = cal.index.is_month_end.astype(int)

        # Indian holiday markers (simplified — expand with actual holiday calendar)
        major_holidays = {
            (1, 26),  # Republic Day
            (8, 15),  # Independence Day
            (10, 2),  # Gandhi Jayanti
        }
        cal["is_national_holiday"] = (
            cal.apply(lambda r: (r["day_of_year"] in [26, 227, 275]), axis=1).astype(int)
        )

        # Indian wedding season (Nov-Feb)
        cal["is_wedding_season"] = cal["month"].isin([11, 12, 1, 2]).astype(int)
        # Summer vacation (May-June)
        cal["is_summer_vacation"] = cal["month"].isin([5, 6]).astype(int)
        # Festival season (Oct-Dec)
        cal["is_festival_season"] = cal["month"].isin([10, 11, 12]).astype(int)

        return cal

    def combine_features(
        self,
        occupancy_features: pd.DataFrame,
        signal_features: pd.DataFrame,
        calendar_features: pd.DataFrame,
    ) -> pd.DataFrame:
        """Merge all feature sets into a single feature vector."""
        combined = calendar_features.copy()

        if not occupancy_features.empty:
            occ = occupancy_features.set_index("check_in_date")
            combined = combined.join(occ[["occupancy_pct", "occupancy_7d_ma", "occupancy_trend"]], how="left")

        if not signal_features.empty:
            combined = combined.join(signal_features[["signal_density", "cumulative_impact"]], how="left")

        # Fill missing values
        combined = combined.fillna(0)
        return combined


feature_store = FeatureStore()
