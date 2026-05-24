"""Sports events ingestion — IPL, cricket, ISL, and other sporting fixtures.

Monitors official sports calendars and sports news to detect
demand-generating sporting events near hotel properties.
"""

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal


class SportsIngestion(BaseIngestionModule):
    """Ingests sports fixture data as demand signals.

    Sources:
    - IPL/BCCI official schedule (web scrape)
    - ISL football calendar
    - Pro Kabaddi League
    - Sports news RSS feeds
    """

    IPL_VENUE_CITIES = [
        "Mumbai", "Bengaluru", "Chennai", "Kolkata", "Hyderabad",
        "Delhi", "Ahmedabad", "Pune", "Jaipur", "Lucknow",
        "Dharamshala", "Mohali", "Guwahati", "Visakhapatnam",
    ]

    def __init__(self):
        super().__init__(name="sports_fixtures", category="sports")

    async def poll(self) -> list[IngestedSignal]:
        """Poll sports calendars and return new signals."""
        signals = []

        # IPL season (Mar-May typically)
        ipl_signals = await self._fetch_ipl_schedule()
        signals.extend(ipl_signals)

        # ISL season (Sep-Mar)
        isl_signals = await self._fetch_isl_schedule()
        signals.extend(isl_signals)

        # Major cricket events (World Cup, Asia Cup, etc.)
        cricket_signals = await self._fetch_cricket_events()
        signals.extend(cricket_signals)

        logger.info(f"Sports ingestion: {len(signals)} signals generated")
        return signals

    async def _fetch_ipl_schedule(self) -> list[IngestedSignal]:
        """Fetch IPL match schedule and generate signals per venue."""
        signals = []
        current_year = datetime.utcnow().year

        # Note: In production, this would scrape the official BCCI/IPL website.
        # For now, we generate template signals for the upcoming IPL season.
        signals.append(
            IngestedSignal(
                source_name="sports_fixtures",
                source_type="web_scrape",
                category="sports",
                title=f"IPL {current_year} Season",
                description=(
                    f"Indian Premier League {current_year} — major cricket tournament "
                    f"spanning 2 months across {len(self.IPL_VENUE_CITIES)} venues. "
                    f"Each match day generates significant hotel demand in host cities."
                ),
                url=f"https://www.iplt20.com",
                confidence=0.85,
                signal_strength=9,
                expected_impact_pct=25.0,
            )
        )

        # Individual match-day signals for each venue
        for city in self.IPL_VENUE_CITIES:
            signals.append(
                IngestedSignal(
                    source_name="sports_fixtures",
                    source_type="web_scrape",
                    category="sports",
                    title=f"IPL Match at {city}",
                    description=f"IPL match day in {city} — expect significant local hotel demand spike.",
                    city=city,
                    expected_impact_pct=15.0,
                    confidence=0.80,
                    signal_strength=7,
                )
            )

        return signals

    async def _fetch_isl_schedule(self) -> list[IngestedSignal]:
        """Fetch ISL football schedule."""
        isl_cities = ["Kolkata", "Mumbai", "Bengaluru", "Chennai", "Goa", "Kerala", "Hyderabad", "Delhi"]
        signals = []
        for city in isl_cities:
            signals.append(
                IngestedSignal(
                    source_name="sports_fixtures",
                    source_type="web_scrape",
                    category="sports",
                    title=f"ISL Match in {city}",
                    description=f"Indian Super League football match in {city}.",
                    city=city,
                    expected_impact_pct=8.0,
                    confidence=0.70,
                    signal_strength=5,
                )
            )
        return signals

    async def _fetch_cricket_events(self) -> list[IngestedSignal]:
        """Fetch major cricket events."""
        return [
            IngestedSignal(
                source_name="sports_fixtures",
                source_type="web_scrape",
                category="sports",
                title="International Cricket Match Series",
                description="Major international cricket series — expect travel from visiting fans.",
                expected_impact_pct=12.0,
                confidence=0.75,
                signal_strength=6,
            )
        ]
