"""Uber surge ingestion module — wraps UberService for the scheduler.

Integrates with the existing BaseIngestionModule interface for registration
in the scheduler alongside all other signal sources.
"""

from __future__ import annotations

from app.ingestion.base import BaseIngestionModule, IngestedSignal
from app.services.uber_service import UberService, CITY_COORDINATES, SURGE_THRESHOLD


class UberIngestion(BaseIngestionModule):
    """Uber surge pricing ingestion.

    Fetches Uber Price Estimates between airport ↔ city centre for all
    tracked cities.  Surge multipliers >1.8x generate demand signals.
    Polls every 2 hours during peak hours (6am–11pm).
    """

    def __init__(self) -> None:
        super().__init__(name="uber_surge", category="tourism")
        self._service = UberService()

    async def poll(self) -> list[IngestedSignal]:
        """Fetch Uber surge data and return any demand signals.

        Note: UberService writes directly to mobility_signals + signals tables.
        Returns IngestedSignal objects for scheduler broadcast.
        """
        result = await self._service.poll()
        signals_created = result.get("signals_created", 0)
        mobility_stored = result.get("mobility_stored", 0)

        if mobility_stored == 0:
            return []  # Outside peak hours

        if signals_created:
            return [
                IngestedSignal(
                    source_name="uber_surge",
                    source_type="api",
                    category="tourism",
                    title=f"Uber surge >{SURGE_THRESHOLD}x in {city} — demand spike likely",
                    description=(
                        f"Uber surge multiplier between {city} airport and "
                        f"city centre indicates high urban mobility demand"
                    ),
                    city=city,
                    expected_impact_pct=15.0,
                    confidence=0.8,
                    signal_strength=8,
                )
                for city in CITY_COORDINATES
            ][:signals_created]

        return [
            IngestedSignal(
                source_name="uber_surge",
                source_type="api",
                category="tourism",
                title=f"Uber mobility: {mobility_stored} cities checked — no surge detected",
                description="Routine Uber pricing fetch — surge within normal range",
                expected_impact_pct=0,
                confidence=1.0,
                signal_strength=0,
            )
        ]

    async def close(self) -> None:
        await self._service.close()
