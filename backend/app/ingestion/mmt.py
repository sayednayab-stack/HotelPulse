"""MakeMyTrip pricing ingestion module — wraps MMTService for the scheduler.

Integrates with the existing BaseIngestionModule interface for registration
in the scheduler alongside all other signal sources.
"""

from __future__ import annotations

from app.ingestion.base import BaseIngestionModule, IngestedSignal
from app.services.mmt_service import MMTService, TRACKED_CITIES


class MMTPricingIngestion(BaseIngestionModule):
    """MakeMyTrip hotel pricing scraper.

    Scrapes hotel listing prices for tracked cities every 6 hours.
    Detects city-wide price surges (>15% WoW) and emits competitor signals.
    """

    def __init__(self) -> None:
        super().__init__(name="mmt_pricing", category="competitor")
        self._service = MMTService()

    async def poll(self) -> list[IngestedSignal]:
        """Run the MMT scraper and return any price surge signals.

        Note: MMTService writes directly to competitor_rates table.
        The IngestedSignals returned here represent any price surge
        signals detected, for scheduler dedup and WebSocket broadcast.
        """
        result = await self._service.poll()
        signals_created = result.get("signals_created", 0)
        rates_stored = result.get("rates_stored", 0)

        if signals_created:
            return [
                IngestedSignal(
                    source_name="mmt_pricing",
                    source_type="scraper",
                    category="competitor",
                    title=f"MMT price surge detected in {city}",
                    description=(
                        f"City-wide hotel prices on MakeMyTrip rose "
                        f"more than 15% week-over-week"
                    ),
                    city=city,
                    expected_impact_pct=10.0,
                    confidence=0.75,
                    signal_strength=7,
                )
                for city in TRACKED_CITIES
            ][:signals_created]

        # Return a single aggregated signal so the scheduler logs activity
        if rates_stored > 0:
            return [
                IngestedSignal(
                    source_name="mmt_pricing",
                    source_type="scraper",
                    category="competitor",
                    title=f"MMT pricing data: {rates_stored} rates across {len(TRACKED_CITIES)} cities",
                    description="Routine pricing data scrape — no surge detected",
                    expected_impact_pct=0,
                    confidence=1.0,
                    signal_strength=0,
                )
            ]
        return []
