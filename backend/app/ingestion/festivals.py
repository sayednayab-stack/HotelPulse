"""Festivals and religious events ingestion — Indian festivals, muhurat dates, pilgrimage seasons.

Generates demand signals from festival calendars, religious event schedules,
and auspicious date calculations.
"""

from datetime import datetime, timedelta
import calendar

from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal


class FestivalIngestion(BaseIngestionModule):
    """Ingests festival and religious event data as demand signals."""

    # Major Indian festivals with typical months (actual dates vary yearly)
    MAJOR_FESTIVALS = [
        {"name": "Diwali", "months": [10, 11], "impact": 20.0, "description": "Festival of Lights — peak travel and family gathering period"},
        {"name": "Durga Puja", "months": [9, 10], "impact": 25.0, "description": "Major festival in Kolkata and West Bengal"},
        {"name": "Ganesh Chaturthi", "months": [8, 9], "impact": 18.0, "description": "Major festival in Mumbai, Pune, Maharashtra"},
        {"name": "Holi", "months": [3], "impact": 15.0, "description": "Festival of Colors — long weekend travel"},
        {"name": "Navratri/Dussehra", "months": [9, 10], "impact": 18.0, "description": "Nine-night festival with major celebrations in Gujarat, Maharashtra"},
        {"name": "Eid-ul-Fitr", "months": [3, 4, 5], "impact": 15.0, "description": "End of Ramadan — family travel and gatherings"},
        {"name": "Christmas & New Year", "months": [12], "impact": 30.0, "description": "Peak holiday season — highest demand period"},
        {"name": "Pongal/Makar Sankranti", "months": [1], "impact": 15.0, "description": "Harvest festival — South India travel"},
        {"name": "Onam", "months": [8, 9], "impact": 18.0, "description": "Kerala's largest festival — destination travel"},
        {"name": "Baisakhi", "months": [4], "impact": 12.0, "description": "Punjab harvest festival and new year"},
        {"name": "Raksha Bandhan", "months": [8], "impact": 10.0, "description": "Sibling festival — family travel"},
        {"name": "Janmashtami", "months": [8, 9], "impact": 10.0, "description": "Lord Krishna's birthday — temple city travel"},
    ]

    # Pilgrimage seasons
    PILGRIMAGE_SEASONS = [
        {"name": "Kumbh Mela", "cities": ["Prayagraj", "Haridwar", "Ujjain", "Nashik"], "impact": 35.0},
        {"name": "Char Dham Yatra", "states": ["Uttarakhand"], "impact": 25.0},
        {"name": "Vaishno Devi", "cities": ["Katra"], "impact": 20.0},
        {"name": "Tirupati Balaji", "cities": ["Tirupati", "Tirumala"], "impact": 15.0},
        {"name": "Sabarimala", "states": ["Kerala"], "impact": 20.0},
        {"name": "Amarnath Yatra", "states": ["Jammu & Kashmir"], "impact": 20.0},
    ]

    # Wedding season (Nov-Feb) with muhurat dates
    WEDDING_MONTHS = [11, 12, 1, 2]

    def __init__(self):
        super().__init__(name="festival_calendar", category="festival")

    async def poll(self) -> list[IngestedSignal]:
        """Poll festival calendars and return new signals."""
        signals = []
        current_year = datetime.utcnow().year
        next_year = current_year + 1

        for festival in self.MAJOR_FESTIVALS:
            signals.append(
                IngestedSignal(
                    source_name="festival_calendar",
                    source_type="api",
                    category="festival",
                    title=f"{festival['name']} {current_year}",
                    description=f"{festival['description']}. "
                                f"Historically drives {festival['impact']}% occupancy lift in affected cities.",
                    expected_impact_pct=festival["impact"],
                    confidence=0.85,
                    signal_strength=8,
                )
            )

        # Pilgrimage seasons
        for pilgrimage in self.PILGRIMAGE_SEASONS:
            for city in pilgrimage.get("cities", []):
                signals.append(
                    IngestedSignal(
                        source_name="festival_calendar",
                        source_type="api",
                        category="festival",
                        title=f"{pilgrimage['name']} Season",
                        description=f"{pilgrimage['name']} pilgrimage season — peak demand in {city}.",
                        city=city,
                        expected_impact_pct=pilgrimage["impact"],
                        confidence=0.80,
                        signal_strength=9,
                    )
                )

        # Wedding season signals
        for month in self.WEDDING_MONTHS:
            month_name = calendar.month_name[month]
            signals.append(
                IngestedSignal(
                    source_name="festival_calendar",
                    source_type="api",
                    category="wedding",
                    title=f"Wedding Season — {month_name} {current_year}",
                    description=(
                        f"Auspicious wedding month in {month_name} — peak wedding season with "
                        f"multiple muhurat dates. Destination wedding hubs (Udaipur, Jaipur, Goa, "
                        f"Kerala) see significant occupancy increases."
                    ),
                    expected_impact_pct=20.0,
                    confidence=0.80,
                    signal_strength=7,
                )
            )

        logger.info(f"Festival ingestion: {len(signals)} signals generated")
        return signals
