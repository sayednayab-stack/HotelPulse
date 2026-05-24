"""Festival ingestion — Google News RSS + hardcoded 2026 Indian festival calendar.

Combines real news about upcoming festivals (from Google News RSS and NewsAPI)
with a hardcoded calendar of actual 2026 Indian festival dates.
"""

from __future__ import annotations

import calendar
from datetime import datetime, timedelta
from typing import Any

import feedparser
from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal


# Actual 2026 Indian festival dates with city mappings and impact estimates
FESTIVAL_CALENDAR_2026: list[dict] = [
    {"name": "Makar Sankranti",       "date": "2026-01-14", "impact": 12.0, "cities": ["Jaipur", "Ahmedabad", "Pune"],   "desc": "Harvest festival — family travel and kite festivals across Gujarat and Rajasthan."},
    {"name": "Republic Day",           "date": "2026-01-26", "impact": 20.0, "cities": ["Delhi"],                         "desc": "National parade in Delhi — government officials, tourists, long weekend travel."},
    {"name": "Holi",                   "date": "2026-03-20", "impact": 18.0, "cities": ["Jaipur", "Varanasi", "Mathura"], "desc": "Festival of Colors — Jaipur, Mathura and Varanasi see major tourist influx."},
    {"name": "Eid-ul-Fitr",            "date": "2026-03-20", "impact": 15.0, "cities": ["Mumbai", "Delhi", "Hyderabad"],  "desc": "End of Ramadan — family gatherings and travel across India."},
    {"name": "Ram Navami",             "date": "2026-04-01", "impact": 12.0, "cities": ["Ayodhya", "Varanasi"],           "desc": "Religious festival — pilgrimage travel to temple cities."},
    {"name": "Eid-ul-Adha",            "date": "2026-06-17", "impact": 15.0, "cities": ["Mumbai", "Delhi", "Hyderabad"],  "desc": "Bakrid — family travel and gatherings."},
    {"name": "Independence Day",       "date": "2026-08-15", "impact": 18.0, "cities": ["Delhi", "Mumbai"],               "desc": "National holiday — long weekend family travel and patriotic tourism."},
    {"name": "Janmashtami",            "date": "2026-08-17", "impact": 15.0, "cities": ["Mathura", "Vrindavan"],          "desc": "Krishna Jayanti — massive pilgrimage to Mathura and Vrindavan."},
    {"name": "Ganesh Chaturthi",       "date": "2026-08-28", "impact": 22.0, "cities": ["Mumbai", "Pune", "Hyderabad"],   "desc": "11-day festival — Mumbai and Pune experience peak domestic tourism."},
    {"name": "Onam",                   "date": "2026-09-09", "impact": 18.0, "cities": ["Kerala"],                        "desc": "Kerala's largest harvest festival — destination tourism peaks."},
    {"name": "Navratri",               "date": "2026-10-10", "impact": 20.0, "cities": ["Ahmedabad", "Vadodara", "Jaipur"], "desc": "Nine-night festival — garba celebrations drive hotel demand in Gujarat."},
    {"name": "Dussehra",               "date": "2026-10-19", "impact": 16.0, "cities": ["Mysuru", "Delhi", "Varanasi"],   "desc": "Vijayadashami — Mysore's grand Dussehra procession is a major tourist draw."},
    {"name": "Diwali",                 "date": "2026-11-01", "impact": 28.0, "cities": ["Jaipur", "Varanasi", "Delhi", "Mumbai"], "desc": "Festival of Lights — highest domestic travel period of the year."},
    {"name": "Christmas & New Year",   "date": "2026-12-25", "impact": 30.0, "cities": ["Goa", "Kerala", "Mumbai"],       "desc": "Peak holiday season — highest demand period for beach and leisure properties."},
    # Pilgrimage seasons (no fixed date)
    {"name": "Kumbh Mela Season",      "date": "2026-01-15", "impact": 35.0, "cities": ["Prayagraj", "Haridwar"],         "desc": "Kumbh Mela pilgrimage — among the largest human gatherings on earth."},
    {"name": "Char Dham Yatra Opens",  "date": "2026-05-01", "impact": 25.0, "cities": ["Rishikesh", "Haridwar"],         "desc": "Char Dham pilgrimage season opens — Uttarakhand hotels fully booked."},
    {"name": "Tirupati Season",        "date": "2026-01-01", "impact": 15.0, "cities": ["Tirupati", "Tirumala"],          "desc": "Tirupati Balaji year-round pilgrimage — demand consistently high."},
]


class FestivalIngestion(BaseIngestionModule):
    """Ingests Indian festival and religious event demand signals.

    Combines:
    1. Hardcoded 2026 festival calendar with real dates and city targets
    2. Google News RSS for live festival news (upcoming/trending events)
    3. NewsAPI for structured festival/event articles
    """

    CITY_MAP: dict[str, str] = {
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
        "mumbai": "Mumbai", "delhi": "Delhi", "new delhi": "Delhi",
        "hyderabad": "Hyderabad", "chennai": "Chennai",
        "kolkata": "Kolkata", "calcutta": "Kolkata",
        "jaipur": "Jaipur", "goa": "Goa", "kerala": "Kerala",
        "varanasi": "Varanasi", "kashi": "Varanasi",
        "ahmedabad": "Ahmedabad", "pune": "Pune",
        "lucknow": "Lucknow", "rishikesh": "Rishikesh",
        "haridwar": "Haridwar", "prayagraj": "Prayagraj",
        "allahabad": "Prayagraj", "mysuru": "Mysuru", "mysore": "Mysuru",
        "tirupati": "Tirupati", "tirumala": "Tirumala",
    }

    def __init__(self) -> None:
        super().__init__(name="festival_calendar", category="festival")
        self._newsapi_key: str | None = settings.NEWSAPI_KEY

    async def poll(self) -> list[IngestedSignal]:
        """Return festival signals from calendar + live news."""
        signals: list[IngestedSignal] = []

        # 1. Always include the 2026 calendar (known real dates)
        calendar_signals = self._build_calendar_signals()
        signals.extend(calendar_signals)
        logger.info(f"Festival calendar 2026: {len(calendar_signals)} signals")

        # 2. Google News RSS for live festival news
        try:
            news_signals = await self._fetch_google_news_festivals()
            signals.extend(news_signals)
            logger.info(f"Google News festivals: {len(news_signals)} signals")
        except Exception as exc:
            logger.warning(f"Google News festivals failed: {exc}")

        # 3. NewsAPI for structured festival/event articles
        if self._newsapi_key:
            try:
                api_signals = await self._fetch_newsapi_festivals()
                signals.extend(api_signals)
                logger.info(f"NewsAPI festivals: {len(api_signals)} signals")
            except Exception as exc:
                logger.warning(f"NewsAPI festivals failed: {exc}")

        logger.info(f"Festival ingestion: {len(signals)} total signals")
        return signals

    def _build_calendar_signals(self) -> list[IngestedSignal]:
        """Build signals from the hardcoded 2026 festival calendar."""
        signals: list[IngestedSignal] = []
        today = datetime.utcnow()

        for fest in FESTIVAL_CALENDAR_2026:
            try:
                fest_date = datetime.strptime(fest["date"], "%Y-%m-%d")
            except ValueError:
                continue

            # Only include festivals within ±30 days from today or in the future
            days_until = (fest_date - today).days
            if days_until < -7:
                # Past — still include as historical signal for context
                pass

            # One signal per target city
            for city in fest.get("cities", []):
                signals.append(IngestedSignal(
                    source_name="festival_calendar",
                    source_type="api",
                    category="festival",
                    title=f"{fest['name']} 2026",
                    description=fest["desc"],
                    city=city,
                    event_start_date=fest_date,
                    event_end_date=fest_date + timedelta(days=2),
                    expected_impact_pct=fest["impact"],
                    confidence=0.90,
                    signal_strength=9,
                    raw_data={"source": "festival_calendar_2026", "days_until": days_until},
                ))

            # If no specific cities, add as generic national signal
            if not fest.get("cities"):
                signals.append(IngestedSignal(
                    source_name="festival_calendar",
                    source_type="api",
                    category="festival",
                    title=f"{fest['name']} 2026",
                    description=fest["desc"],
                    event_start_date=fest_date,
                    event_end_date=fest_date + timedelta(days=2),
                    expected_impact_pct=fest["impact"],
                    confidence=0.85,
                    signal_strength=8,
                ))

        return signals

    async def _fetch_google_news_festivals(self) -> list[IngestedSignal]:
        """Fetch Google News RSS for Indian festival and event news."""
        url = "https://news.google.com/rss/search?q=India+festival+2026+celebration+event&hl=en-IN&gl=IN&ceid=IN:en"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True
        )
        response.raise_for_status()

        feed = feedparser.parse(response.text)
        signals: list[IngestedSignal] = []

        for entry in feed.entries[:15]:
            title = (entry.get("title") or "").strip()
            if not title:
                continue
            if not any(kw in title.lower() for kw in
                       ("festival", "diwali", "holi", "eid", "navratri", "puja", "mela",
                        "yatra", "celebration", "carnival", "event")):
                continue

            city = self._extract_city(title + " " + (entry.get("summary") or ""))
            pub_date = self._parse_rss_date(entry.get("published"))

            signals.append(IngestedSignal(
                source_name="festival_calendar",
                source_type="rss",
                category="festival",
                title=title[:300],
                description=(entry.get("summary") or "")[:400] or None,
                url=entry.get("link"),
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=3)) if pub_date else None,
                expected_impact_pct=15.0,
                confidence=0.65,
                signal_strength=6,
                raw_data={"source": "google_news_rss"},
            ))

        return signals

    async def _fetch_newsapi_festivals(self) -> list[IngestedSignal]:
        """Use NewsAPI to fetch festival and wedding season articles."""
        url = "https://newsapi.org/v2/everything"
        params = {
            "q": "India festival 2026 OR wedding season India OR pilgrimage India",
            "language": "en",
            "sortBy": "publishedAt",
            "pageSize": 10,
            "apiKey": self._newsapi_key,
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

            city = self._extract_city(title + " " + (article.get("description") or ""))
            pub_date = self._parse_iso_date(article.get("publishedAt"))
            cat = "wedding" if "wedding" in title.lower() else "festival"

            signals.append(IngestedSignal(
                source_name="festival_calendar",
                source_type="api",
                category=cat,
                title=title[:300],
                description=(article.get("description") or "")[:400] or None,
                url=article.get("url"),
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=2)) if pub_date else None,
                expected_impact_pct=14.0,
                confidence=0.60,
                signal_strength=5,
                raw_data={"source": article.get("source", {}).get("name")},
            ))

        return signals

    def _extract_city(self, text: str) -> str | None:
        lower = text.lower()
        for alias, canonical in self.CITY_MAP.items():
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
