"""Convention & trade fair ingestion — structured Indian exhibition and MICE event calendar.

Sources:
1. **Hardcoded calendar** of major Indian trade fairs, expos, and conventions
   (predictable annual events — IITF, Auto Expo, BioAsia, Vibrant Gujarat, etc.)
2. **Google News RSS** for convention/event news
3. **Template** as guaranteed fallback
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal


# Hardcoded major Indian trade fair & convention calendar (2025-2026)
# These are well-known annual/scheduled events with predictable dates.
TRADE_FAIR_CALENDAR: list[dict[str, Any]] = [
    # -- Jan-Mar 2026 --
    {"name": "Vibrant Gujarat Summit", "date": "2026-01-10", "end": "2026-01-12",
     "city": "Ahmedabad", "attendees": "50,000+", "impact": 25.0, "type": "corporate"},
    {"name": "Auto Expo 2026", "date": "2026-01-15", "end": "2026-01-19",
     "city": "Delhi", "attendees": "1,000,000+", "impact": 30.0, "type": "corporate"},
    {"name": "BioAsia 2026", "date": "2026-02-10", "end": "2026-02-12",
     "city": "Hyderabad", "attendees": "5,000+", "impact": 20.0, "type": "corporate"},
    {"name": "India Energy Week", "date": "2026-02-15", "end": "2026-02-18",
     "city": "Mumbai", "attendees": "10,000+", "impact": 22.0, "type": "corporate"},
    {"name": "Aero India", "date": "2026-02-18", "end": "2026-02-22",
     "city": "Bengaluru", "attendees": "500,000+", "impact": 28.0, "type": "corporate"},
    {"name": "IITF (India International Trade Fair)", "date": "2026-02-25", "end": "2026-03-05",
     "city": "Delhi", "attendees": "1,500,000+", "impact": 25.0, "type": "corporate"},

    # -- Apr-Jun 2026 --
    {"name": "IIJS (India International Jewellery Show)", "date": "2026-04-05", "end": "2026-04-09",
     "city": "Mumbai", "attendees": "30,000+", "impact": 20.0, "type": "corporate"},
    {"name": "Pharma Expo India", "date": "2026-04-10", "end": "2026-04-12",
     "city": "Hyderabad", "attendees": "8,000+", "impact": 18.0, "type": "corporate"},
    {"name": "India Food Forum", "date": "2026-05-12", "end": "2026-05-14",
     "city": "Mumbai", "attendees": "3,000+", "impact": 15.0, "type": "corporate"},
    {"name": "National Conference on Tourism", "date": "2026-06-15", "end": "2026-06-17",
     "city": "Jaipur", "attendees": "1,500+", "impact": 15.0, "type": "corporate"},

    # -- Jul-Sep 2026 --
    {"name": "India International Textile Expo", "date": "2026-07-10", "end": "2026-07-14",
     "city": "Mumbai", "attendees": "20,000+", "impact": 18.0, "type": "corporate"},
    {"name": "TIECON (Tie Global Summit)", "date": "2026-08-15", "end": "2026-08-17",
     "city": "Bengaluru", "attendees": "5,000+", "impact": 20.0, "type": "corporate"},
    {"name": "Startup India Innovation Week", "date": "2026-09-01", "end": "2026-09-07",
     "city": "Delhi", "attendees": "10,000+", "impact": 18.0, "type": "corporate"},
    {"name": "GITEX India", "date": "2026-09-15", "end": "2026-09-17",
     "city": "Bengaluru", "attendees": "15,000+", "impact": 22.0, "type": "corporate"},

    # -- Oct-Dec 2026 --
    {"name": "India Mobile Congress", "date": "2026-10-10", "end": "2026-10-14",
     "city": "Delhi", "attendees": "100,000+", "impact": 28.0, "type": "corporate"},
    {"name": "International Film Festival of India (IFFI)", "date": "2026-11-15", "end": "2026-11-23",
     "city": "Goa", "attendees": "50,000+", "impact": 30.0, "type": "corporate"},
    {"name": "India International Travel Mart (IITM)", "date": "2026-11-20", "end": "2026-11-22",
     "city": "Delhi", "attendees": "20,000+", "impact": 22.0, "type": "corporate"},
    {"name": "Raahgiri — India Urban Festival", "date": "2026-12-05", "end": "2026-12-07",
     "city": "Delhi", "attendees": "10,000+", "impact": 12.0, "type": "corporate"},
]


class ConventionIngestion(BaseIngestionModule):
    """Ingests Indian trade fair, exhibition, and convention demand signals.

    These are structured, predictable MICE events that drive significant
    corporate and business traveller demand to specific cities on known dates.
    """

    def __init__(self) -> None:
        super().__init__(name="convention_tracker", category="corporate")

    async def poll(self) -> list[IngestedSignal]:
        signals: list[IngestedSignal] = []

        # 1. Hardcoded trade fair calendar (always included)
        calendar_signals = self._build_calendar_signals()
        signals.extend(calendar_signals)
        logger.info(f"Trade fair calendar: {len(calendar_signals)} signals")

        # 2. Google News RSS for convention/event news (supplement)
        try:
            news_signals = await self._fetch_convention_news()
            signals.extend(news_signals)
            logger.info(f"Convention news: {len(news_signals)} signals")
        except Exception as exc:
            logger.warning(f"Convention RSS failed: {exc}")

        if not signals:
            logger.info("No convention data available — using template signals")
            return self._template_signals()

        return signals

    def _build_calendar_signals(self) -> list[IngestedSignal]:
        """Build signals from the hardcoded trade fair calendar."""
        signals: list[IngestedSignal] = []
        today = datetime.utcnow()

        for fair in TRADE_FAIR_CALENDAR:
            try:
                start = datetime.strptime(fair["date"], "%Y-%m-%d")
                end = datetime.strptime(fair["end"], "%Y-%m-%d")
            except (ValueError, KeyError):
                continue

            # Skip events more than 6 months past
            if (start - today).days < -180:
                continue

            # Scale confidence based on how far out the event is
            days_until = (start - today).days
            if days_until < 0:
                confidence = 0.95  # Happening now or just happened
            elif days_until < 30:
                confidence = 0.90
            elif days_until < 90:
                confidence = 0.85
            elif days_until < 180:
                confidence = 0.75
            else:
                confidence = 0.60

            signals.append(IngestedSignal(
                source_name="convention_tracker", source_type="api",
                category=fair.get("type", "corporate"),
                title=f"{fair['name']} {start.year}",
                description=(
                    f"{fair['name']} in {fair['city']}. "
                    f"Expected attendance: {fair.get('attendees', 'N/A')}. "
                    f"Major corporate travel demand driver."
                ),
                city=fair["city"],
                event_start_date=start,
                event_end_date=end,
                expected_impact_pct=fair["impact"],
                confidence=confidence,
                signal_strength=min(9, max(5, int(fair["impact"] / 3))),
            ))

        return signals

    async def _fetch_convention_news(self) -> list[IngestedSignal]:
        """Search Google News RSS for convention/expo news in India."""
        url = "https://news.google.com/rss/search?q=India+conference+OR+expo+OR+exhibition+OR+trade+fair+2026&hl=en-IN&gl=IN&ceid=IN:en"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
        )
        response.raise_for_status()

        import xml.etree.ElementTree as ET
        root = ET.fromstring(response.text)
        entries = root.findall(".//item")

        signals: list[IngestedSignal] = []
        for entry in entries[:15]:
            title = (entry.findtext("title") or "").strip()
            if not title:
                continue

            matched_city = self._find_city(title)
            if not matched_city:
                continue

            pub_date = self._parse_rss_date(entry.findtext("pubDate"))

            signals.append(IngestedSignal(
                source_name="convention_tracker", source_type="rss", category="corporate",
                title=title[:300],
                description=(entry.findtext("description") or "")[:400] or None,
                url=entry.findtext("link"),
                city=matched_city,
                event_start_date=pub_date or datetime.utcnow(),
                event_end_date=(pub_date or datetime.utcnow()) + timedelta(days=3),
                expected_impact_pct=15.0,
                confidence=0.55,
                signal_strength=5,
            ))

        return signals

    @staticmethod
    def _find_city(text: str) -> str | None:
        cities = [
            "Delhi", "Mumbai", "Bengaluru", "Hyderabad", "Chennai",
            "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Lucknow",
            "Chandigarh", "Goa", "Kerala", "Gurugram",
        ]
        for city in cities:
            if city.lower() in text.lower():
                return city
        return None

    @staticmethod
    def _parse_rss_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(date_str).replace(tzinfo=None)
        except Exception:
            return None

    def _template_signals(self) -> list[IngestedSignal]:
        return [
            IngestedSignal(
                source_name="convention_tracker", source_type="template", category="corporate",
                title="Major trade fair in Mumbai",
                description="Large-scale trade exhibition in Mumbai expected to draw 50,000+ visitors over 5 days.",
                city="Mumbai",
                event_start_date=datetime.utcnow() + timedelta(days=30),
                event_end_date=datetime.utcnow() + timedelta(days=35),
                expected_impact_pct=22.0,
                confidence=0.70,
                signal_strength=7,
            ),
            IngestedSignal(
                source_name="convention_tracker", source_type="template", category="corporate",
                title="Tech conference in Bengaluru",
                description="Annual technology summit in Bengaluru driving corporate demand.",
                city="Bengaluru",
                event_start_date=datetime.utcnow() + timedelta(days=45),
                event_end_date=datetime.utcnow() + timedelta(days=47),
                expected_impact_pct=18.0,
                confidence=0.65,
                signal_strength=6,
            ),
        ]
