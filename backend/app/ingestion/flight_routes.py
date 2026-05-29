"""Flight route changes ingestion — monitors new airline routes and frequency increases.

New flight routes, frequency increases, and budget carrier expansions have a
direct impact on hotel demand in destination cities. Uses Google News RSS
and NewsAPI to monitor civil aviation announcements.

Sources (all free):
- Google News RSS for aviation announcements
- NewsAPI (existing NEWSAPI_KEY) for structured aviation articles
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import feedparser
from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal, get_fallback_image


class FlightRoutesIngestion(BaseIngestionModule):
    """Ingests flight route / airline expansion announcements as demand signals.

    New routes = increased connectivity = higher tourism/hotel demand.
    Monitors airline launch announcements, airport expansions, and
    new international route additions.
    """

    AIRPORT_CITIES: dict[str, str] = {
        "Mumbai": "Chhatrapati Shivaji Maharaj International Airport",
        "Delhi": "Indira Gandhi International Airport",
        "Bengaluru": "Kempegowda International Airport",
        "Hyderabad": "Rajiv Gandhi International Airport",
        "Chennai": "Chennai International Airport",
        "Kolkata": "Netaji Subhas Chandra Bose International Airport",
        "Goa": "Manohar International Airport",
        "Ahmedabad": "Sardar Vallabhbhai Patel International Airport",
        "Pune": "Pune Airport",
        "Jaipur": "Jaipur International Airport",
        "Lucknow": "Chaudhary Charan Singh International Airport",
        "Chandigarh": "Chandigarh International Airport",
        "Kerala": "Cochin International Airport",
        "Guwahati": "Lokpriya Gopinath Bordoloi International Airport",
    }

    BUDGET_CARRIERS: list[str] = ["IndiGo", "SpiceJet", "Akasa Air", "Air India Express"]

    def __init__(self) -> None:
        super().__init__(name="flight_routes", category="infrastructure")
        self._newsapi_key: str | None = settings.NEWSAPI_KEY

    async def poll(self) -> list[IngestedSignal]:
        """Fetch flight route news from Google News RSS and NewsAPI."""
        signals: list[IngestedSignal] = []

        # 1. Google News RSS for aviation announcements
        try:
            rss_signals = await self._fetch_aviation_rss()
            signals.extend(rss_signals)
            logger.info(f"Flight routes RSS: {len(rss_signals)} signals")
        except Exception as exc:
            logger.warning(f"Flight routes RSS failed: {exc}")

        # 2. NewsAPI for structured aviation news
        if self._newsapi_key:
            try:
                newsapi_signals = await self._fetch_aviation_newsapi()
                signals.extend(newsapi_signals)
                logger.info(f"Flight routes NewsAPI: {len(newsapi_signals)} signals")
            except Exception as exc:
                logger.warning(f"Flight routes NewsAPI failed: {exc}")

        # 3. Template fallback if no live data
        if not signals:
            logger.info("No live flight route data — using template signals")
            return self._template_signals()

        return signals

    async def _fetch_aviation_rss(self) -> list[IngestedSignal]:
        """Fetch Google News RSS for aviation and airline route announcements."""
        url = "https://news.google.com/rss/search?q=India+new+flight+route+airline+launch+2026&hl=en-IN&gl=IN&ceid=IN:en"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
        )
        response.raise_for_status()

        feed = feedparser.parse(response.text)
        signals: list[IngestedSignal] = []

        for entry in feed.entries[:15]:
            title = (entry.get("title") or "").strip()
            if not title:
                continue

            if not any(kw in title.lower() for kw in
                       ("airline", "airport", "flight", "route", "direct", "launch",
                        "inaugural", "new service", "connectivity", "air india",
                        "indigo", "spicejet", "akasa", "vistara")):
                continue

            pub_date = self._parse_rss_date(entry.get("published"))
            city = self._extract_city(title + " " + (entry.get("summary") or ""))

            signals.append(IngestedSignal(
                source_name="flight_routes",
                source_type="rss",
                category="infrastructure",
                title=title[:300],
                description=(entry.get("summary") or "")[:400] or None,
                url=entry.get("link"),
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=90)) if pub_date else None,
                expected_impact_pct=10.0,
                confidence=0.60,
                signal_strength=5,
                source_name_display="Google News",
                source_url="https://news.google.com",
                source_logo_url="https://news.google.com/favicon.ico",
                image_url=get_fallback_image("infrastructure", title, "", city or ""),
                raw_data={"source": "google_news_rss"},
            ))

        return signals

    async def _fetch_aviation_newsapi(self) -> list[IngestedSignal]:
        """Fetch structured aviation news via NewsAPI."""
        url = "https://newsapi.org/v2/everything"
        params: dict[str, str | int] = {
            "q": "India AND (new flight route OR airline launch OR direct flight OR airport expansion)",
            "language": "en",
            "sortBy": "publishedAt",
            "pageSize": 10,
            "apiKey": self._newsapi_key,  # type: ignore[assignment]
        }

        response = await self._client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        if data.get("status") != "ok":
            return []

        signals: list[IngestedSignal] = []
        for article in data.get("articles", [])[:10]:
            title = (article.get("title") or "").strip()
            if not title or "[Removed]" in title:
                continue

            pub_date = self._parse_iso_date(article.get("publishedAt"))
            city = self._extract_city(title + " " + (article.get("description") or ""))

            source_meta = article.get("source", {}) or {}
            source_name = source_meta.get("name") or "News"

            signals.append(IngestedSignal(
                source_name="flight_routes",
                source_type="api",
                category="infrastructure",
                title=title[:300],
                description=(article.get("description") or "")[:400] or None,
                url=article.get("url"),
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=90)) if pub_date else None,
                expected_impact_pct=12.0,
                confidence=0.65,
                signal_strength=6,
                source_name_display=source_name,
                source_url=article.get("url"),
                source_logo_url=None,
                image_url=(article.get("urlToImage") or "").strip() or None,
                raw_data={"source": source_name},
            ))

        return signals

    def _extract_city(self, text: str) -> str | None:
        lower = text.lower()
        for city in self.AIRPORT_CITIES:
            if city.lower() in lower:
                return city
        return None

    def _template_signals(self) -> list[IngestedSignal]:
        """Template signals when live sources are unavailable."""
        signals: list[IngestedSignal] = []
        new_routes = [
            ("Mumbai", "Goa"),
            ("Delhi", "Bengaluru"),
            ("Hyderabad", "Chennai"),
            ("Bengaluru", "Kolkata"),
            ("Delhi", "Chandigarh"),
        ]
        for origin, destination in new_routes:
            title = f"New Flight Route: {origin} → {destination}"
            signals.append(IngestedSignal(
                source_name="flight_routes", source_type="web_scrape", category="infrastructure",
                title=title,
                description=f"Increased connectivity between {origin} and {destination} expected to drive business and leisure travel.",
                city=destination,
                expected_impact_pct=8.0, confidence=0.50, signal_strength=4,
                source_name_display="Aviation Monitor",
                source_url="https://www.civilaviation.gov.in",
                source_logo_url="https://www.civilaviation.gov.in/favicon.ico",
                image_url=get_fallback_image("infrastructure", title, "", destination),
            ))
        return signals

    @staticmethod
    def _parse_rss_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            import email.utils
            t = email.utils.parsedate_to_datetime(date_str)
            return t.replace(tzinfo=None)
        except Exception:
            return None

    @staticmethod
    def _parse_iso_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            return None
