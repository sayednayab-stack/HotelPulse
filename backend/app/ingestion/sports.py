"""Sports ingestion — uses Google News RSS + NewsAPI (existing key).

Fetches real IPL, ISL, cricket, and kabaddi news from live sources.
Extracts city/venue information and match dates from article titles.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

import feedparser
from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal


class SportsIngestion(BaseIngestionModule):
    """Ingests real sports event news as demand signals.

    Sources (all free, no extra API key needed):
    - Google News RSS for IPL cricket query
    - Google News RSS for ISL football query
    - ESPN Cricinfo RSS for live match coverage
    - NewsAPI (existing NEWSAPI_KEY) for sports articles
    """

    IPL_VENUE_CITIES = [
        "Mumbai", "Bengaluru", "Chennai", "Kolkata", "Hyderabad",
        "Delhi", "Ahmedabad", "Pune", "Jaipur", "Lucknow",
        "Dharamshala", "Mohali", "Guwahati", "Visakhapatnam",
    ]

    ISL_CITIES = [
        "Kolkata", "Mumbai", "Bengaluru", "Chennai", "Goa",
        "Kerala", "Hyderabad", "Delhi", "Jamshedpur",
    ]

    CITY_ALIASES: dict[str, str] = {
        "bangalore": "Bengaluru", "bengaluru": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai", "wankhede": "Mumbai",
        "delhi": "Delhi", "new delhi": "Delhi", "kotla": "Delhi",
        "kolkata": "Kolkata", "eden gardens": "Kolkata", "calcutta": "Kolkata",
        "hyderabad": "Hyderabad", "uppal": "Hyderabad",
        "chennai": "Chennai", "chepauk": "Chennai",
        "ahmedabad": "Ahmedabad", "narendra modi": "Ahmedabad",
        "pune": "Pune", "jaipur": "Jaipur", "lucknow": "Lucknow",
        "dharamshala": "Dharamshala", "mohali": "Mohali",
        "guwahati": "Guwahati", "visakhapatnam": "Visakhapatnam",
        "goa": "Goa", "kerala": "Kerala",
    }

    def __init__(self) -> None:
        super().__init__(name="sports_fixtures", category="sports")
        self._newsapi_key: str | None = settings.NEWSAPI_KEY

    async def poll(self) -> list[IngestedSignal]:
        """Fetch real sports news from multiple free sources."""
        signals: list[IngestedSignal] = []

        # 1. Google News RSS — IPL cricket (live, no key)
        try:
            ipl = await self._fetch_google_news_rss(
                "IPL 2026 cricket match India venue",
                category="sports",
                base_impact=15.0,
                confidence=0.80,
                strength=7,
            )
            signals.extend(ipl)
            logger.info(f"Google News IPL: {len(ipl)} signals")
        except Exception as exc:
            logger.warning(f"Google News IPL failed: {exc}")

        # 2. Google News RSS — ISL football (live, no key)
        try:
            isl = await self._fetch_google_news_rss(
                "ISL Indian Super League 2026 football match",
                category="sports",
                base_impact=8.0,
                confidence=0.70,
                strength=5,
            )
            signals.extend(isl)
            logger.info(f"Google News ISL: {len(isl)} signals")
        except Exception as exc:
            logger.warning(f"Google News ISL failed: {exc}")

        # 3. ESPN Cricinfo RSS (live cricket coverage)
        try:
            espn = await self._fetch_espncricinfo_rss()
            signals.extend(espn)
            logger.info(f"ESPN Cricinfo: {len(espn)} signals")
        except Exception as exc:
            logger.warning(f"ESPN Cricinfo RSS failed: {exc}")

        # 4. NewsAPI with existing key (Pro Kabaddi, cricket tournaments)
        if self._newsapi_key:
            try:
                newsapi = await self._fetch_newsapi_sports()
                signals.extend(newsapi)
                logger.info(f"NewsAPI sports: {len(newsapi)} signals")
            except Exception as exc:
                logger.warning(f"NewsAPI sports failed: {exc}")

        if signals:
            logger.info(f"Sports ingestion: {len(signals)} real signals total")
            return signals

        logger.warning("All sports sources failed — using template fallback")
        return self._template_signals()

    async def _fetch_google_news_rss(
        self,
        query: str,
        category: str,
        base_impact: float,
        confidence: float,
        strength: int,
    ) -> list[IngestedSignal]:
        """Fetch Google News RSS feed for a sports query."""
        encoded = query.replace(" ", "+")
        url = f"https://news.google.com/rss/search?q={encoded}&hl=en-IN&gl=IN&ceid=IN:en"

        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True
        )
        response.raise_for_status()

        feed = feedparser.parse(response.text)
        signals: list[IngestedSignal] = []

        for entry in feed.entries[:20]:
            title = (entry.get("title") or "").strip()
            if not title:
                continue

            city = self._extract_city(title + " " + (entry.get("summary") or ""))
            pub_date = self._parse_rss_date(entry.get("published"))

            # Boost impact for confirmed match-day articles
            impact = base_impact
            title_lower = title.lower()
            if any(kw in title_lower for kw in ("match", "vs", "live", "tonight", "today")):
                impact = base_impact * 1.3

            signals.append(IngestedSignal(
                source_name="sports_fixtures",
                source_type="rss",
                category=category,
                title=title[:300],
                description=(entry.get("summary") or "")[:400] or None,
                url=entry.get("link"),
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=1)) if pub_date else None,
                expected_impact_pct=round(impact, 1),
                confidence=confidence,
                signal_strength=strength,
                raw_data={"source": "google_news_rss", "published": entry.get("published")},
            ))

        return signals

    async def _fetch_espncricinfo_rss(self) -> list[IngestedSignal]:
        """Fetch ESPN Cricinfo RSS for latest cricket match updates."""
        url = "https://www.espncricinfo.com/rss/content/story/feeds/0.xml"
        response = await self._client.get(
            url, headers={"User-Agent": "Mozilla/5.0 HotelPulse/1.0"}, follow_redirects=True
        )
        response.raise_for_status()

        feed = feedparser.parse(response.text)
        signals: list[IngestedSignal] = []

        for entry in feed.entries[:15]:
            title = (entry.get("title") or "").strip()
            if not title:
                continue

            city = self._extract_city(title + " " + (entry.get("summary") or ""))
            pub_date = self._parse_rss_date(entry.get("published"))

            signals.append(IngestedSignal(
                source_name="sports_fixtures",
                source_type="rss",
                category="sports",
                title=title[:300],
                description=(entry.get("summary") or "")[:400] or None,
                url=entry.get("link"),
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=1)) if pub_date else None,
                expected_impact_pct=12.0,
                confidence=0.75,
                signal_strength=6,
                raw_data={"source": "espncricinfo_rss"},
            ))

        return signals

    async def _fetch_newsapi_sports(self) -> list[IngestedSignal]:
        """Use NewsAPI (existing key) to fetch IPL, kabaddi, ISL articles."""
        url = "https://newsapi.org/v2/everything"
        params = {
            "q": "IPL 2026 OR ISL football OR Pro Kabaddi India",
            "language": "en",
            "sortBy": "publishedAt",
            "pageSize": 15,
            "apiKey": self._newsapi_key,
        }

        response = await self._client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        if data.get("status") != "ok":
            return []

        signals: list[IngestedSignal] = []
        for article in data.get("articles", [])[:15]:
            title = (article.get("title") or "").strip()
            if not title or "[Removed]" in title:
                continue

            city = self._extract_city(title + " " + (article.get("description") or ""))
            pub_date = self._parse_iso_date(article.get("publishedAt"))

            signals.append(IngestedSignal(
                source_name="sports_fixtures",
                source_type="api",
                category="sports",
                title=title[:300],
                description=(article.get("description") or "")[:400] or None,
                url=article.get("url"),
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=1)) if pub_date else None,
                expected_impact_pct=12.0,
                confidence=0.78,
                signal_strength=6,
                raw_data={"source": article.get("source", {}).get("name")},
            ))

        return signals

    def _extract_city(self, text: str) -> str | None:
        lower = text.lower()
        for alias, canonical in self.CITY_ALIASES.items():
            if alias in lower:
                return canonical
        return None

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

    def _template_signals(self) -> list[IngestedSignal]:
        """Fallback hardcoded signals when all live sources fail."""
        signals = []
        for city in self.IPL_VENUE_CITIES:
            signals.append(IngestedSignal(
                source_name="sports_fixtures", source_type="web_scrape", category="sports",
                title=f"IPL Match at {city}",
                description=f"IPL match day in {city} — expect significant hotel demand spike.",
                city=city, expected_impact_pct=15.0, confidence=0.80, signal_strength=7,
            ))
        return signals
