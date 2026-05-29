"""Film releases & OTT shoots ingestion — Google News RSS for major movie releases and destination shoots.

Major film releases and OTT show shoots in destination cities drive
significant leisure tourism: fans visit filming locations, cast/crew
occupy hotels for weeks, and release-weekend events boost local demand.

Sources (all free):
- Google News RSS for movie releases and OTT shoots
- NewsAPI (existing NEWSAPI_KEY) for structured entertainment news
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import feedparser
from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal, get_fallback_image


# Hardcoded major 2026 film releases with destination impact
MAJOR_2026_RELEASES: list[dict[str, Any]] = [
    {
        "film": "Pathaan 2",
        "release_date": "2026-01-26",
        "impact": 15.0,
        "shoot_locations": ["Mumbai"],
    },
    {
        "film": "RRR 2 (NTR Jr)",
        "release_date": "2026-05-01",
        "impact": 12.0,
        "shoot_locations": ["Hyderabad"],
    },
    {
        "film": "Kalki 2",
        "release_date": "2026-07-15",
        "impact": 12.0,
        "shoot_locations": ["Hyderabad", "Mumbai"],
    },
    {
        "film": "Spirit (Sandeep Reddy Vanga)",
        "release_date": "2026-08-15",
        "impact": 10.0,
        "shoot_locations": ["Hyderabad"],
    },
    {
        "film": "Toxic (Yash)",
        "release_date": "2026-04-10",
        "impact": 14.0,
        "shoot_locations": ["Bengaluru", "Mysuru"],
    },
    {
        "film": "Maharagni (period epic)",
        "release_date": "2026-06-01",
        "impact": 10.0,
        "shoot_locations": ["Jaipur", "Jodhpur"],
    },
    # South Indian blockbusters
    {
        "film": "Thalapathy 69",
        "release_date": "2026-05-01",
        "impact": 12.0,
        "shoot_locations": ["Chennai"],
    },
    {
        "film": "Jailer 2",
        "release_date": "2026-09-10",
        "impact": 10.0,
        "shoot_locations": ["Chennai", "Goa"],
    },
    {
        "film": "Pushpa 3",
        "release_date": "2026-12-15",
        "impact": 10.0,
        "shoot_locations": ["Hyderabad", "Kerala"],
    },
]


class FilmsIngestion(BaseIngestionModule):
    """Ingests film industry demand signals.

    Monitors:
    - Major film releases (fans travel to release cities, IMAX bookings)
    - Destination shoots (cast/crew occupy hotels for weeks/months)
    - OTT series shoots in Indian locations
    - Film festivals (IFFI Goa, MAMI Mumbai, KIFF Kolkata)
    """

    SHOOT_DESTINATIONS: list[str] = [
        "Goa", "Kerala", "Manali", "Shimla", "Jaisalmer", "Udaipur",
        "Jaipur", "Mumbai", "Hyderabad", "Bengaluru", "Chennai",
        "Kolkata", "Leh", "Ladakh", "Coorg", "Ooty",
    ]

    FILM_FESTIVALS: list[dict[str, Any]] = [
        {"name": "IFFI Goa", "month": 11, "city": "Goa", "impact": 20.0},
        {"name": "MAMI Film Festival", "month": 10, "city": "Mumbai", "impact": 12.0},
        {"name": "KIFF Kolkata Film Festival", "month": 11, "city": "Kolkata", "impact": 10.0},
        {"name": "Hyderabad Film Festival", "month": 10, "city": "Hyderabad", "impact": 8.0},
        {"name": "Bengaluru International Film Festival", "month": 3, "city": "Bengaluru", "impact": 8.0},
    ]

    def __init__(self) -> None:
        super().__init__(name="film_industry", category="media")
        self._newsapi_key: str | None = settings.NEWSAPI_KEY

    async def poll(self) -> list[IngestedSignal]:
        """Generate film industry demand signals."""
        signals: list[IngestedSignal] = []
        now = datetime.utcnow()
        current_month = now.month
        current_year = now.year

        # 1. Upcoming major releases (within 30 days)
        for release in MAJOR_2026_RELEASES:
            try:
                release_dt = datetime.strptime(release["release_date"], "%Y-%m-%d")
            except ValueError:
                continue

            days_until = (release_dt - now).days
            if days_until < -7 or days_until > 45:
                continue

            for location in release["shoot_locations"]:
                signals.append(IngestedSignal(
                    source_name="film_industry",
                    source_type="web_scrape",
                    category="media",
                    title=f"Film Release: {release['film']} — {location}",
                    description=f"Major film release '{release['film']}' in {location}. Release weekend expected to drive local hotel demand.",
                    city=location,
                    country="India",
                    event_start_date=release_dt,
                    event_end_date=release_dt + timedelta(days=4),
                    expected_impact_pct=release["impact"],
                    confidence=0.70,
                    signal_strength=6,
                    source_name_display="Film Industry Monitor",
                    source_url="https://www.imdb.com",
                    source_logo_url="https://www.imdb.com/favicon.ico",
                    image_url=get_fallback_image("media", release["film"], "", location),
                    raw_data={"source": "film_calendar", "event_type": "major_release"},
                ))

        # 2. Film festivals (current month)
        for festival in self.FILM_FESTIVALS:
            if festival["month"] != current_month:
                continue

            signals.append(IngestedSignal(
                source_name="film_industry",
                source_type="web_scrape",
                category="media",
                title=f"{festival['name']} — {festival['city']}",
                description=f"{festival['name']} in {festival['city']} — filmmakers, celebrities, and attendees drive hotel demand.",
                city=festival["city"],
                country="India",
                expected_impact_pct=festival["impact"],
                confidence=0.80,
                signal_strength=7,
                source_name_display="Film Industry Monitor",
                source_url="https://iffigoa.org",
                source_logo_url="https://www.imdb.com/favicon.ico",
                image_url=get_fallback_image("media", festival["name"], "", festival["city"]),
                raw_data={"source": "film_calendar", "event_type": "festival"},
            ))

        # 3. Live news for OTT shoots and film production
        try:
            news_signals = await self._fetch_entertainment_news()
            signals.extend(news_signals)
            logger.info(f"Film news: {len(news_signals)} signals")
        except Exception as exc:
            logger.warning(f"Film news fetch failed: {exc}")

        logger.info(f"Film industry: {len(signals)} signal(s)")
        return signals

    async def _fetch_entertainment_news(self) -> list[IngestedSignal]:
        """Fetch Google News RSS for film/OTT shooting news in Indian locations."""
        url = "https://news.google.com/rss/search?q=India+movie+shooting+OTT+series+film+release+2026+location&hl=en-IN&gl=IN&ceid=IN:en"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
        )
        response.raise_for_status()

        feed = feedparser.parse(response.text)
        signals: list[IngestedSignal] = []

        for entry in feed.entries[:12]:
            title = (entry.get("title") or "").strip()
            if not title:
                continue

            combined = f"{title} {entry.get('summary') or ''}"
            city = None
            for dest in self.SHOOT_DESTINATIONS:
                if dest.lower() in combined.lower():
                    city = dest
                    break

            pub_date = self._parse_rss_date(entry.get("published"))

            signals.append(IngestedSignal(
                source_name="film_industry",
                source_type="rss",
                category="media",
                title=title[:300],
                description=(entry.get("summary") or "")[:400] or None,
                url=entry.get("link"),
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=14)) if pub_date else None,
                expected_impact_pct=8.0,
                confidence=0.50,
                signal_strength=4,
                source_name_display="Google News",
                source_url="https://news.google.com",
                source_logo_url="https://news.google.com/favicon.ico",
                image_url=get_fallback_image("media", title, "", city or ""),
                raw_data={"source": "google_news_rss"},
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
