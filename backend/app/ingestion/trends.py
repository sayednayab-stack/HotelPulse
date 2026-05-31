"""Google Trends ingestion module — wraps the TrendsService for the scheduler.

Integrates with the existing BaseIngestionModule interface so it can be
registered in the scheduler alongside all other signal sources.
"""

from __future__ import annotations

from app.ingestion.base import BaseIngestionModule, IngestedSignal
from app.services.trends_service import TrendsService, TRACKED_CITIES


class TrendsIngestion(BaseIngestionModule):
    """Google Trends search volume ingestion.

    Tracks weekly search volume (0–100) for hotel-demand keywords across
    tracked cities.  Scores >70 are flagged as rising demand signals.
    """

    def __init__(self) -> None:
        super().__init__(name="google_trends", category="social_media")
        self._service = TrendsService()

    async def poll(self) -> list[IngestedSignal]:
        """Fetch trend data and return any rising signals.

        Note: TrendsService writes directly to the DB (trends + signals tables).
        The IngestedSignals returned here are used by the scheduler for
        deduplication and WebSocket broadcast.
        """
        result = await self._service.poll()
        signals_created = result.get("signals_created", 0)

        # Return placeholder signals so the scheduler can broadcast to WebSocket
        # The actual Signal records are created by TrendsService._create_rising_signal()
        # We return IngestedSignal objects for broadcast metadata only.
        if signals_created:
            return [
                IngestedSignal(
                    source_name="google_trends",
                    source_type="api",
                    category="social_media",
                    title=f"Google Trends: {signals_created} rising keywords",
                    description=f"{signals_created} keywords crossed the {TrendsService.RISING_THRESHOLD}/100 threshold",
                    city=city,
                    expected_impact_pct=5.0,
                    confidence=0.7,
                    signal_strength=5,
                )
                for city in TRACKED_CITIES
            ][:signals_created]
        return []
