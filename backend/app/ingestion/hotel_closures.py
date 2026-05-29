"""Hotel closure monitoring — detects competitor hotels under renovation or closure.

Sources (priority order):
1. Google News RSS for hotel renovation/closure news
2. NewsAPI for structured hotel business articles (when ``NEWSAPI_KEY`` is set)
3. Template signals as guaranteed fallback
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal
from app.ingestion.weather import CITY_COORDS

# Major hotel chains and properties across HotelPulse cities
MAJOR_HOTELS: list[str] = [
    "Taj", "Oberoi", "ITC", "Marriott", "Hilton", "Hyatt",
    "Accor", "IHG", "Radisson", "Lemon Tree", "Sarovar",
    "Lalit", "Park Hyatt", "JW Marriott", "Ritz-Carlton",
    "Westin", "Sheraton", "Leela", "Four Seasons", "Fairmont",
]

CLOSURE_KEYWORDS: list[str] = [
    "renovation", "closure", "temporarily closed", "under renovation",
    "ceases operations", "permanently closed", "conversion",
    "rebranding", "change of ownership", "sold",
]


class HotelClosureIngestion(BaseIngestionModule):
    """Ingests hotel closure/renovation signals.

    When a hotel in a city closes or undergoes major renovation,
    demand shifts to remaining hotels — creating a pricing opportunity.
    """

    def __init__(self) -> None:
        super().__init__(name="hotel_closures", category="competitor")
        self._api_key: str | None = settings.NEWSAPI_KEY

    async def poll(self) -> list[IngestedSignal]:
        signals: list[IngestedSignal] = []

        # 1. Google News RSS
        try:
            rss_signals = await self._fetch_rss_closures()
            signals.extend(rss_signals)
            logger.info(f"Hotel closures RSS: {len(rss_signals)} signals")
        except Exception as exc:
            logger.warning(f"Hotel closures RSS failed: {exc}")

        # 2. NewsAPI supplement (if key available)
        if self._api_key and not signals:
            try:
                api_signals = await self._fetch_newsapi_closures()
                signals.extend(api_signals)
                logger.info(f"Hotel closures NewsAPI: {len(api_signals)} signals")
            except Exception as exc:
                logger.warning(f"Hotel closures NewsAPI failed: {exc}")

        # 3. Template fallback
        if not signals:
            logger.info("No live hotel closure sources — using template signals")
            return self._template_signals()

        return signals

    async def _fetch_rss_closures(self) -> list[IngestedSignal]:
        """Search Google News RSS for hotel renovation/closure news in India."""
        query = "India hotel renovation OR closure OR temporarily closed"
        url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
        )
        response.raise_for_status()

        root = ET.fromstring(response.text)
        entries = root.findall(".//item")
        signals: list[IngestedSignal] = []

        for entry in entries[:20]:
            title = (entry.findtext("title") or "").strip()
            if not title:
                continue

            # Match against known hotels
            matched_hotel = self._find_hotel(title)
            if not matched_hotel:
                continue

            matched_city = self._find_city(title)
            if not matched_city:
                continue

            pub_date = self._parse_rss_date(entry.findtext("pubDate"))

            signals.append(IngestedSignal(
                source_name="hotel_closures", source_type="rss", category="competitor",
                title=title[:300],
                description=(entry.findtext("description") or "")[:400] or None,
                url=entry.findtext("link"),
                city=matched_city,
                event_start_date=pub_date or datetime.utcnow(),
                event_end_date=pub_date + timedelta(days=90) if pub_date else datetime.utcnow() + timedelta(days=90),
                expected_impact_pct=8.0,
                confidence=0.55,
                signal_strength=5,
            ))

        return signals

    async def _fetch_newsapi_closures(self) -> list[IngestedSignal]:
        """Search NewsAPI for hotel closure articles."""
        url = "https://newsapi.org/v2/everything"
        query = "India AND (hotel AND (renovation OR closure OR temporarily closed OR sold))"
        params: dict[str, Any] = {
            "q": query,
            "language": "en",
            "sortBy": "publishedAt",
            "pageSize": 15,
            "apiKey": self._api_key,
        }
        response = await self._client.get(url, params=params, timeout=15.0)
        response.raise_for_status()
        data = response.json()

        signals: list[IngestedSignal] = []
        for article in data.get("articles", []):
            title = (article.get("title") or "").strip()
            if not title:
                continue

            matched_hotel = self._find_hotel(title)
            if not matched_hotel:
                continue

            matched_city = self._find_city(title + " " + (article.get("description") or ""))
            if not matched_city:
                continue

            pub_date = self._parse_newsapi_date(article.get("publishedAt"))

            signals.append(IngestedSignal(
                source_name="hotel_closures", source_type="api", category="competitor",
                title=title[:300],
                description=(article.get("description") or "")[:400] or None,
                url=article.get("url"),
                city=matched_city,
                event_start_date=pub_date or datetime.utcnow(),
                event_end_date=pub_date + timedelta(days=90) if pub_date else datetime.utcnow() + timedelta(days=90),
                expected_impact_pct=8.0,
                confidence=0.55,
                signal_strength=5,
            ))

        return signals

    def _find_hotel(self, text: str) -> str | None:
        """Return the first major hotel chain matched in text."""
        text_lower = text.lower()
        for hotel in MAJOR_HOTELS:
            if hotel.lower() in text_lower:
                return hotel
        return None

    def _find_city(self, text: str) -> str | None:
        """Return the first HotelPulse city matched in text."""
        text_lower = text.lower()
        for city in CITY_COORDS:
            if city.lower() in text_lower:
                return city
        # Broader Indian city map as fallback
        extra_cities = {
            "bangalore": "Bengaluru",
            "bombay": "Mumbai",
            "calcutta": "Kolkata",
            "madras": "Chennai",
            "pune": "Pune",
            "ahmedabad": "Ahmedabad",
            "jaipur": "Jaipur",
            "lucknow": "Lucknow",
            "chandigarh": "Chandigarh",
            "goa": "Goa",
            "kerala": "Kerala",
            "gurgaon": "Gurugram",
            "delhi": "Delhi",
            "hyderabad": "Hyderabad",
        }
        for alias, canonical in extra_cities.items():
            if alias in text_lower:
                return canonical
        return None

    def _template_signals(self) -> list[IngestedSignal]:
        return [
            IngestedSignal(
                source_name="hotel_closures", source_type="template", category="competitor",
                title="Major hotel renovation in Mumbai",
                description="A key competitor hotel in Mumbai is undergoing major renovation, reducing local room supply.",
                city="Mumbai",
                event_start_date=datetime.utcnow(),
                event_end_date=datetime.utcnow() + timedelta(days=90),
                expected_impact_pct=8.0,
                confidence=0.55,
                signal_strength=5,
            ),
            IngestedSignal(
                source_name="hotel_closures", source_type="template", category="competitor",
                title="Hotel closure in Delhi",
                description="A business hotel in Delhi has temporarily closed for conversion, shifting demand to nearby properties.",
                city="Delhi",
                event_start_date=datetime.utcnow(),
                event_end_date=datetime.utcnow() + timedelta(days=120),
                expected_impact_pct=6.0,
                confidence=0.50,
                signal_strength=4,
            ),
        ]

    # -- helpers ---------------------------------------------------------------

    @staticmethod
    def _parse_rss_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(date_str).replace(tzinfo=None)
        except Exception:
            return None

    @staticmethod
    def _parse_newsapi_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            return None


# -- end of file --

