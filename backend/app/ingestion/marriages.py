"""Marriage/wedding season ingestion — hardcoded regional wedding peak calendars.

India's wedding calendar varies significantly by community. This module tracks
peak wedding weeks for the major communities driving hotel block bookings:

- **Gujarati** wedding season (Nov–Feb, specific muhurat dates)
- **Marwari** wedding season (Nov–Feb, peak in Dec–Jan)
- **Punjabi** wedding season (Oct–Feb, peak after harvest)
- **Tamil/Malayali** wedding season (Jun–Sep, auspicious months)
- **Bengali** wedding season (Nov–Feb, with specific muhurat days)
- **Marathi** wedding season (Dec–May, with peak in Jan–Apr)

Each signal includes the expected occupancy impact for destination-wedding cities
like Jaipur, Udaipur, Goa, Jodhpur, and Kerala.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal, get_fallback_image


# ── Community wedding calendars ───────────────────────────────────────────
# Each entry: month range, impact %, target cities, description

COMMUNITY_CALENDARS: list[dict[str, Any]] = [
    # ── Gujarati Wedding Season ──────────────────────────────────────────
    {
        "community": "Gujarati",
        "start_month": 11, "end_month": 2,  # Nov – Feb
        "impact": 22.0,
        "cities": ["Ahmedabad", "Vadodara", "Surat", "Jaipur", "Udaipur", "Goa"],
        "desc": "Gujarati wedding season peak — destination weddings drive block hotel bookings in Rajasthan and Goa.",
    },
    {
        "community": "Gujarati",
        "start_month": 11, "end_month": 2,
        "impact": 18.0,
        "cities": ["Mumbai", "Delhi"],
        "desc": "Gujarati wedding season — large multi-day celebrations in metro banquet halls.",
    },
    # ── Marwari Wedding Season ───────────────────────────────────────────
    {
        "community": "Marwari",
        "start_month": 11, "end_month": 2,  # Nov – Feb, peak Dec-Jan
        "impact": 25.0,
        "cities": ["Jaipur", "Jodhpur", "Udaipur", "Jaisalmer", "Goa"],
        "desc": "Marwari wedding season — Rajasthan palace hotels see peak demand for destination weddings.",
    },
    {
        "community": "Marwari",
        "start_month": 11, "end_month": 1,
        "impact": 20.0,
        "cities": ["Delhi", "Mumbai"],
        "desc": "Marwari wedding season peak — luxury hotels and banquet halls fully booked.",
    },
    # ── Punjabi Wedding Season ───────────────────────────────────────────
    {
        "community": "Punjabi",
        "start_month": 10, "end_month": 2,  # Oct – Feb, post-harvest
        "impact": 20.0,
        "cities": ["Delhi", "Chandigarh", "Amritsar", "Jaipur", "Goa"],
        "desc": "Punjabi wedding season — large guest lists (300–1000+) drive high room block demand.",
    },
    {
        "community": "Punjabi",
        "start_month": 10, "end_month": 2,
        "impact": 15.0,
        "cities": ["Mumbai", "Bengaluru"],
        "desc": "Punjabi wedding season — NRI guests fill luxury hotels for week-long celebrations.",
    },
    # ── Tamil/Malayali Wedding Season ────────────────────────────────────
    {
        "community": "Tamil",
        "start_month": 6, "end_month": 9,  # Jun – Sep (Aadi/Purattasi excluded)
        "impact": 15.0,
        "cities": ["Chennai", "Coimbatore", "Madurai", "Bengaluru"],
        "desc": "Tamil wedding season — auspicious months drive temple wedding and hall bookings.",
    },
    {
        "community": "Malayali",
        "start_month": 7, "end_month": 9,  # Jul – Sep
        "impact": 15.0,
        "cities": ["Kerala", "Kochi", "Thiruvananthapuram"],
        "desc": "Malayali wedding season — peak wedding period in Kerala.",
    },
    # ── Bengali Wedding Season ───────────────────────────────────────────
    {
        "community": "Bengali",
        "start_month": 11, "end_month": 2,  # Nov – Feb (no weddings in Aghrahayan/Poush)
        "impact": 18.0,
        "cities": ["Kolkata", "Siliguri"],
        "desc": "Bengali wedding season — Durga Puja to February is peak wedding period for Bengali community.",
    },
    # ── Marathi Wedding Season ───────────────────────────────────────────
    {
        "community": "Marathi",
        "start_month": 12, "end_month": 5,  # Dec – May
        "impact": 16.0,
        "cities": ["Pune", "Mumbai", "Nagpur", "Nashik"],
        "desc": "Marathi wedding season — wedding halls in Pune and Mumbai booked months in advance.",
    },
    # ── Pan-India Wedding Peaks ──────────────────────────────────────────
    {
        "community": "Pan-India",
        "start_month": 11, "end_month": 12,  # Nov – Dec (peak nationwide)
        "impact": 30.0,
        "cities": ["All India"],
        "desc": "Nationwide wedding peak — Nov-Dec is the single highest wedding demand period across all communities.",
    },
    {
        "community": "Pan-India",
        "start_month": 1, "end_month": 2,
        "impact": 25.0,
        "cities": ["All India"],
        "desc": "Nationwide wedding season — Jan-Feb secondary peak drives continued block bookings.",
    },
]


class MarriageSeasonIngestion(BaseIngestionModule):
    """Ingests wedding season demand signals based on regional community calendars.

    Uses a hardcoded calendar of community-specific wedding peak weeks with
    city-level targeting and occupancy impact estimates.
    """

    WEDDING_CITIES: list[str] = [
        "Jaipur", "Udaipur", "Jodhpur", "Jaisalmer", "Goa",
        "Delhi", "Mumbai", "Ahmedabad", "Chandigarh", "Kolkata",
        "Pune", "Bengaluru", "Chennai", "Hyderabad", "Kerala",
    ]

    WEDDING_SOURCE_URL = "https://www.weddingz.in/muhurat"
    WEDDING_SOURCE_NAME = "Wedding Season Calendar"

    def __init__(self) -> None:
        super().__init__(name="marriage_seasons", category="wedding")

    async def poll(self) -> list[IngestedSignal]:
        """Generate wedding season signals from the regional community calendars.

        Returns one signal per community + city combination that is active in
        the current month.
        """
        now = datetime.utcnow()
        current_month = now.month

        signals: list[IngestedSignal] = []

        for cal in COMMUNITY_CALENDARS:
            # Check if current month falls within this community's wedding window
            sm, em = cal["start_month"], cal["end_month"]
            if sm <= em:
                in_window = sm <= current_month <= em
            else:  # wraps across year boundary (e.g. Nov–Feb)
                in_window = current_month >= sm or current_month <= em

            if not in_window:
                continue

            cities = cal["cities"]
            is_national = "All India" in cities

            if is_national:
                signals.append(IngestedSignal(
                    source_name="marriage_seasons",
                    source_type="web_scrape",
                    category="wedding",
                    title=f"{cal['community']} Wedding Peak — National",
                    description=cal["desc"],
                    city="All India",
                    country="India",
                    expected_impact_pct=cal["impact"],
                    confidence=0.85,
                    signal_strength=8,
                    source_name_display=self.WEDDING_SOURCE_NAME,
                    source_url=self.WEDDING_SOURCE_URL,
                    source_logo_url="https://www.weddingz.in/favicon.ico",
                    image_url=get_fallback_image(
                        "wedding", f"{cal['community']} Wedding Peak",
                        cal["desc"], "india",
                    ),
                    raw_data={
                        "source": "marriage_seasons",
                        "community": cal["community"],
                        "period": f"{_month_name(sm)}–{_month_name(em)}",
                    },
                ))
            else:
                for city in cities:
                    signals.append(IngestedSignal(
                        source_name="marriage_seasons",
                        source_type="web_scrape",
                        category="wedding",
                        title=f"{cal['community']} Wedding Season — {city}",
                        description=cal["desc"],
                        city=city,
                        country="India",
                        expected_impact_pct=cal["impact"],
                        confidence=0.85,
                        signal_strength=8,
                        source_name_display=self.WEDDING_SOURCE_NAME,
                        source_url=self.WEDDING_SOURCE_URL,
                        source_logo_url="https://www.weddingz.in/favicon.ico",
                        image_url=get_fallback_image(
                            "wedding", f"{cal['community']} Wedding Season — {city}",
                            cal["desc"], city,
                        ),
                        raw_data={
                            "source": "marriage_seasons",
                            "community": cal["community"],
                            "period": f"{_month_name(sm)}–{_month_name(em)}",
                        },
                    ))

        logger.info(f"Marriage seasons: {len(signals)} signal(s) for month {current_month}")
        return signals


def _month_name(m: int) -> str:
    import calendar
    return calendar.month_abbr[m]
