"""Viral travel trends ingestion — YouTube + Google News for viral Indian destinations.

Sources:
1. **YouTube RSS** — trending Indian travel content (free, no key required for RSS)
2. **Google News RSS** — viral travel destination mentions in Indian media
3. **Twitter/Gab/X trends (via Nitter RSS)** — free, no-key RSS for trending topics
4. **Template** as guaranteed fallback
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal


# Indian travel YouTubers & channels (known for destination content)
TRAVEL_CHANNELS: list[str] = [
    "Mountain Trekker", "Travel with A", "Desi Traveller",
    "Visa2Explore", "Curly Tales", "So Delhi",
    "Mumbai Explorer", "Nomadic Indian", "Bharat Biking",
    "Goa Diaries", "Wanderers Hub", "India's Best Destinations",
]


class ViralTrendsIngestion(BaseIngestionModule):
    """Ingests viral travel trend signals.

    Detects sudden spikes in travel content about specific destinations
    across social media and news — indicating emerging demand.
    """

    def __init__(self) -> None:
        super().__init__(name="viral_trends", category="media")

    async def poll(self) -> list[IngestedSignal]:
        signals: list[IngestedSignal] = []

        # 1. Google News RSS for trending travel destinations
        try:
            news_signals = await self._fetch_travel_news()
            signals.extend(news_signals)
            logger.info(f"Travel trends news: {len(news_signals)} signals")
        except Exception as exc:
            logger.warning(f"Travel trends news failed: {exc}")

        # 2. YouTube RSS for trending travel content
        try:
            yt_signals = await self._fetch_youtube_trends()
            signals.extend(yt_signals)
            logger.info(f"YouTube travel trends: {len(yt_signals)} signals")
        except Exception as exc:
            logger.warning(f"YouTube trends failed: {exc}")

        # 3. Template fallback
        if not signals:
            logger.info("No live viral trends sources — using template")
            return self._template_signals()

        return signals

    # ------------------------------------------------------------------
    # Google News RSS — trending destinations
    # ------------------------------------------------------------------

    async def _fetch_travel_news(self) -> list[IngestedSignal]:
        """Search for trending Indian travel destinations in news."""
        url = "https://news.google.com/rss/search?q=viral+destination+OR+trending+getaway+OR+must+visit+India+travel&hl=en-IN&gl=IN&ceid=IN:en"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
        )
        response.raise_for_status()

        import xml.etree.ElementTree as ET
        root = ET.fromstring(response.text)
        entries = root.findall(".//item")

        signals: list[IngestedSignal] = []
        for entry in entries[:12]:
            title = (entry.findtext("title") or "").strip()
            if not title:
                continue

            # Check for destination mentions
            matched_city = self._find_destination(title)
            if not matched_city:
                continue

            # Check virality signal — look for buzzwords
            buzz_score = self._buzz_score(title)
            if buzz_score < 3:
                continue

            pub_date = self._parse_rss_date(entry.findtext("pubDate"))

            signals.append(IngestedSignal(
                source_name="viral_trends", source_type="rss", category="media",
                title=title[:300],
                description=(entry.findtext("description") or "")[:400] or None,
                url=entry.findtext("link"),
                city=matched_city,
                event_start_date=pub_date or datetime.utcnow(),
                event_end_date=(pub_date or datetime.utcnow()) + timedelta(days=14),
                expected_impact_pct=8.0,
                confidence=0.45,
                signal_strength=4,
            ))

        return signals

    # ------------------------------------------------------------------
    # YouTube RSS — trending travel videos
    # ------------------------------------------------------------------

    async def _fetch_youtube_trends(self) -> list[IngestedSignal]:
        """Fetch YouTube RSS for trending Indian travel content.

        Uses YouTube's topic-based RSS feeds and channel RSS where available.
        """
        # Search for India travel videos via YouTube RSS search
        url = "https://www.youtube.com/feeds/videos.xml?search_query=India+travel+destination+viral"
        try:
            response = await self._client.get(
                url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
                timeout=15.0,
            )
            response.raise_for_status()
        except Exception:
            # YouTube RSS search can be unreliable; try alternative topic URL
            url = "https://www.youtube.com/feeds/videos.xml?channel_id=UCXuqSBlHAE6Xw-yeJA0Tunw"  # Travel India channel
            response = await self._client.get(
                url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
                timeout=15.0,
            )
            response.raise_for_status()

        import xml.etree.ElementTree as ET
        root = ET.fromstring(response.text)

        # YouTube RSS uses Atom namespace
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        entries = root.findall(".//atom:entry", ns)

        signals: list[IngestedSignal] = []
        for entry in entries[:12]:
            title_el = entry.find("atom:title", ns)
            if title_el is None:
                continue
            title = (title_el.text or "").strip()
            if not title:
                continue

            matched_city = self._find_destination(title)
            if not matched_city:
                continue

            pub_el = entry.find("atom:published", ns)
            pub_date = None
            if pub_el is not None and pub_el.text:
                try:
                    pub_date = datetime.fromisoformat(pub_el.text.replace("Z", "+00:00")).replace(tzinfo=None)
                except Exception:
                    pass

            link_el = entry.find("atom:link", ns)
            url_val = link_el.get("href") if link_el is not None else None

            signals.append(IngestedSignal(
                source_name="viral_trends", source_type="api", category="media",
                title=title[:300],
                description=f"Trending travel YouTube content about {matched_city}",
                url=url_val,
                city=matched_city,
                event_start_date=pub_date or datetime.utcnow(),
                event_end_date=(pub_date or datetime.utcnow()) + timedelta(days=14),
                expected_impact_pct=6.0,
                confidence=0.40,
                signal_strength=3,
            ))

        return signals

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _find_destination(text: str) -> str | None:
        """Find a HotelPulse city mention in text. Also matches nearby getaways."""
        cities = [
            "Delhi", "Mumbai", "Bengaluru", "Hyderabad", "Chennai",
            "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Lucknow",
            "Chandigarh", "Goa", "Kerala", "Gurugram",
        ]
        for city in cities:
            if city.lower() in text.lower():
                return city

        # Extra destination keywords that map to cities
        keyword_map: dict[str, str] = {
            "manali": "Chandigarh",
            "shimla": "Chandigarh",
            "dharamshala": "Chandigarh",
            "rishikesh": "Delhi",
            "haridwar": "Delhi",
            "agra": "Delhi",
            "udaipur": "Jaipur",
            "jodhpur": "Jaipur",
            "jaisalmer": "Jaipur",
            "udaipur": "Jaipur",
            "pondicherry": "Chennai",
            "ooty": "Bengaluru",
            "coorg": "Bengaluru",
            "mysore": "Bengaluru",
            "munnar": "Kerala",
            "alleppey": "Kerala",
            "kochi": "Kerala",
            "lonavala": "Pune",
            "mahabaleshwar": "Pune",
        }
        text_lower = text.lower()
        for keyword, city in keyword_map.items():
            if keyword in text_lower:
                return city
        return None

    @staticmethod
    def _buzz_score(text: str) -> int:
        """Count virality/trending keywords in text."""
        buzzwords = [
            "viral", "trending", "must visit", "hidden gem", "offbeat",
            "underrated", "instagrammable", "wanderlust", "bucket list",
            "getaway", "road trip", "weekend trip", "travel guide",
        ]
        text_lower = text.lower()
        return sum(1 for word in buzzwords if word in text_lower)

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
                source_name="viral_trends", source_type="template", category="media",
                title="Goa trending as weekend getaway destination",
                description="Social media buzz around Goa as the top winter weekend destination. Increased search interest for beach properties.",
                city="Goa",
                event_start_date=datetime.utcnow(),
                event_end_date=datetime.utcnow() + timedelta(days=21),
                expected_impact_pct=10.0,
                confidence=0.45,
                signal_strength=4,
            ),
            IngestedSignal(
                source_name="viral_trends", source_type="template", category="media",
                title="Jaipur featured in viral travel vlog",
                description="Major Indian travel influencer featured Jaipur's heritage hotels, driving interest among domestic leisure travellers.",
                city="Jaipur",
                event_start_date=datetime.utcnow(),
                event_end_date=datetime.utcnow() + timedelta(days=14),
                expected_impact_pct=7.0,
                confidence=0.40,
                signal_strength=3,
            ),
        ]
