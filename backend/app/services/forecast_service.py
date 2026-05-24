"""Service layer — forecast business logic."""

from datetime import date, datetime
from typing import Any

from loguru import logger

from app.ml.pipeline import pipeline


class ForecastService:
    """Business logic for demand forecasting operations."""

    async def generate_forecast(
        self,
        property_id: str,
        city: str,
        bookings_data: list[dict],
        signals_data: list[dict],
        total_rooms: int = 100,
        baseline_occupancy: float | None = None,
    ) -> dict[str, Any]:
        """Generate a full forecast for a property.

        Args:
            property_id: UUID of the property
            city: Property city name
            bookings_data: List of historical booking records
            signals_data: List of active signal/event records
            total_rooms: Total room count
            baseline_occupancy: Override baseline occupancy %

        Returns:
            Complete forecast result with surges, actions, explanations
        """
        import pandas as pd

        bookings_df = pd.DataFrame(bookings_data) if bookings_data else pd.DataFrame()
        signals_df = pd.DataFrame(signals_data) if signals_data else pd.DataFrame()

        result = await pipeline.run_forecast(
            property_id=property_id,
            city=city,
            bookings_df=bookings_df,
            signals_df=signals_df,
            total_rooms=total_rooms,
            baseline_occupancy=baseline_occupancy,
        )

        return result

    async def get_property_forecasts(
        self,
        property_id: str,
        days_ahead: int = 30,
    ) -> list[dict]:
        """Retrieve active forecasts for a property."""
        # Placeholder — will query DB when integrated
        return []

    async def acknowledge_forecast(self, forecast_id: str) -> bool:
        """Mark a forecast as actioned by the hotel team."""
        logger.info(f"Forecast {forecast_id} acknowledged")
        return True


forecast_service = ForecastService()
