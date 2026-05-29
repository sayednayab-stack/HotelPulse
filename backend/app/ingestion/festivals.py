"""Festival ingestion — Calendarific API + Google News RSS + 2026 fallback calendar.

Combines:
1. **Calendarific API** (when ``CALENDARIFIC_API_KEY`` is set) — real Indian
   state-wise public holidays for the current year. Free tier: 1,000 req/day.
2. **Google News RSS** for live festival news (upcoming/trending events)
3. **NewsAPI** for structured festival/event articles (if ``NEWSAPI_KEY`` is set)
4. **Hardcoded 2026 festival calendar** as guaranteed fallback
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Any

import feedparser
from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal, fetch_og_image


# ── Mapping Calendarific "type" → HotelPulse category ───────────────────
# Calendarific returns holiday types like "National holiday", "Religious holiday",
# "Regional holiday", "Observance", etc.
_TYPE_TO_CATEGORY: dict[str, str] = {
    "national holiday": "festival",
    "regional holiday": "festival",
    "religious holiday": "festival",
    "observance": "festival",
    "season": "festival",
    "restricted holiday": "festival",
}

# Map Calendarific "type" text → occupancy impact estimate
_TYPE_TO_IMPACT: dict[str, float] = {
    "national holiday": 20.0,
    "regional holiday": 15.0,
    "religious holiday": 18.0,
    "restricted holiday": 8.0,
    "observance": 10.0,
    "season": 10.0,
}

# Indian state ISO codes for targeted Calendarific queries.
# Only querying key states to stay within free tier.
KEY_STATES: dict[str, str] = {
    "IN-DL": "Delhi",
    "IN-MH": "Mumbai",
    "IN-KA": "Bengaluru",
    "IN-TN": "Chennai",
    "IN-TG": "Hyderabad",
    "IN-WB": "Kolkata",
    "IN-GJ": "Ahmedabad",
    "IN-RJ": "Jaipur",
    "IN-UP": "Lucknow",
    "IN-PB": "Chandigarh",
    "IN-GA": "Goa",
    "IN-KL": "Kerala",
    "IN-HR": "Gurugram",
}

# Fallback: actual 2026 Indian festival dates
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

    Sources (priority order):
    1. Calendarific API (live state-wise holiday data)
    2. Google News RSS (upcoming/trending festival news)
    3. NewsAPI (structured festival articles)
    4. Hardcoded 2026 festival calendar (guaranteed fallback)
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
        self._calendarific_key: str | None = settings.CALENDARIFIC_API_KEY

    async def poll(self) -> list[IngestedSignal]:
        """Return festival signals from live API + live news + fallback calendar."""
        signals: list[IngestedSignal] = []
        have_live_data = False

        # 1. Calendarific API (live holiday data — best signal quality)
        if self._calendarific_key:
            try:
                api_signals = await self._fetch_calendarific_holidays()
                if api_signals:
                    signals.extend(api_signals)
                    have_live_data = True
                    logger.info(f"Calendarific: {len(api_signals)} holiday signals")
            except Exception as exc:
                logger.warning(f"Calendarific API failed ({exc}) — fallback to calendar")

        # 2. Only include hardcoded calendar if we don't have live Calendarific data
        if not have_live_data:
            calendar_signals = self._build_calendar_signals()
            signals.extend(calendar_signals)
            logger.info(f"Festival calendar 2026: {len(calendar_signals)} signals (fallback)")

        # 3. Google News RSS for live festival news (always run — supplements both sources)
        try:
            news_signals = await self._fetch_google_news_festivals()
            signals.extend(news_signals)
            logger.info(f"Google News festivals: {len(news_signals)} signals")
        except Exception as exc:
            logger.warning(f"Google News festivals failed: {exc}")

        # 4. NewsAPI for structured festival/event articles
        if self._newsapi_key:
            try:
                api_signals = await self._fetch_newsapi_festivals()
                signals.extend(api_signals)
                logger.info(f"NewsAPI festivals: {len(api_signals)} signals")
            except Exception as exc:
                logger.warning(f"NewsAPI festivals failed: {exc}")

        logger.info(f"Festival ingestion: {len(signals)} total signals")
        return signals

    # ------------------------------------------------------------------
    # Calendarific API
    # ------------------------------------------------------------------

    async def _fetch_calendarific_holidays(self) -> list[IngestedSignal]:
        """Fetch Indian holidays from Calendarific API.

        Makes one request for national holidays, plus one per key state.
        Stays well within the 1,000 req/day free tier (~15 requests per poll).
        """
        signals: list[IngestedSignal] = []
        current_year = datetime.utcnow().year

        # Fetch national holidays
        try:
            national = await self._call_calendarific(
                year=current_year, country="IN",
            )
            for holiday in national:
                sigs = self._calendarific_to_signals(holiday, is_national=True)
                signals.extend(sigs)
        except Exception as exc:
            logger.warning(f"Calendarific national holidays failed: {exc}")

        # Fetch state-specific holidays for key states
        for state_code, city_name in KEY_STATES.items():
            try:
                state_holidays = await self._call_calendarific(
                    year=current_year, country="IN", location=state_code,
                )
                for holiday in state_holidays:
                    sigs = self._calendarific_to_signals(
                        holiday, is_national=False, default_city=city_name,
                    )
                    signals.extend(sigs)
            except Exception as exc:
                logger.debug(f"Calendarific {state_code} failed: {exc}")
                continue

        return signals

    async def _call_calendarific(
        self, year: int, country: str, location: str | None = None,
    ) -> list[dict]:
        """Make a Calendarific API request and return the holidays array."""
        url = "https://calendarific.com/api/v2/holidays"
        params: dict[str, Any] = {
            "api_key": self._calendarific_key,
            "country": country,
            "year": year,
        }
        if location:
            params["location"] = location

        response = await self._client.get(url, params=params, timeout=15.0)
        response.raise_for_status()
        data = response.json()

        return data.get("response", {}).get("holidays", [])

    def _calendarific_to_signals(
        self,
        holiday: dict[str, Any],
        is_national: bool = False,
        default_city: str | None = None,
    ) -> list[IngestedSignal]:
        """Convert a Calendarific holiday dict to **one consolidated IngestedSignal**.

        Unlike previous implementations that generated one signal per city,
        this returns a single signal with ``city="All India"`` and lists
        all affected cities in the description. This prevents UI clutter
        from N identical festival cards.
        """
        name = (holiday.get("name") or "").strip()
        if not name:
            return []

        date_info = holiday.get("date", {})
        iso_date = date_info.get("iso")
        if not iso_date:
            return []

        try:
            event_start = datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            return []

        # Normalise: strip to date-only, no timezone
        event_start = event_start.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)

        types = holiday.get("type", [])
        type_str = " ".join(types).lower() if types else "observance"
        category = _TYPE_TO_CATEGORY.get(type_str, "festival")

        # Look for wedding/vivaah-related keywords
        desc_text = (holiday.get("description") or "").lower()
        if "wedding" in desc_text or "vivaah" in desc_text or "muhurat" in desc_text:
            category = "wedding"

        impact = _TYPE_TO_IMPACT.get(type_str, 10.0)
        description = holiday.get("description") or name
        description = description[:400]

        # Determine which cities this holiday affects
        cities = self._holiday_affected_cities(
            types, name, is_national=is_national, default_city=default_city,
        )

        if cities:
            city_list_str = ", ".join(cities)
            if city_list_str not in (description or ""):
                description = f"Affecting {city_list_str}. {description}"
            city = "All India"
        else:
            city = None

        return [IngestedSignal(
            source_name="festival_calendar", source_type="api", category=category,
            title=f"{name} {event_start.year}",
            description=description[:400] if description else None,
            city=city,
            state="India" if city == "All India" else None,
            event_start_date=event_start,
            event_end_date=event_start + timedelta(days=1),
            expected_impact_pct=impact,
            confidence=0.85,
            signal_strength=8,
            source_name_display="Calendarific",
            source_url="https://www.calendarific.com",
            source_logo_url="https://calendarific.com/favicon.ico",
        )]

    @staticmethod
    def _holiday_affected_cities(
        types: list[str],
        name: str,
        is_national: bool,
        default_city: str | None,
    ) -> list[str]:
        """Determine which HotelPulse cities are affected by a holiday."""
        ALL_CITIES = [
            "Delhi", "Mumbai", "Bengaluru", "Hyderabad", "Chennai",
            "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Lucknow",
            "Chandigarh", "Goa", "Kerala", "Gurugram",
        ]

        type_str = " ".join(types).lower()

        # National holidays affect all cities
        if "national holiday" in type_str or is_national:
            return ALL_CITIES

        # If we have a default city from the state query, use it
        if default_city:
            return [default_city]

        return []

    # ------------------------------------------------------------------
    # Hardcoded 2026 calendar fallback
    # ------------------------------------------------------------------

    def _build_calendar_signals(self) -> list[IngestedSignal]:
        """Build signals from the hardcoded 2026 festival calendar.

        Returns **one consolidated signal per festival** listing all
        affected cities in the description instead of N per-city signals.
        """
        signals: list[IngestedSignal] = []
        today = datetime.utcnow()

        for fest in FESTIVAL_CALENDAR_2026:
            try:
                fest_date = datetime.strptime(fest["date"], "%Y-%m-%d")
            except ValueError:
                continue

            days_until = (fest_date - today).days
            cities = fest.get("cities", [])

            # Build description listing all cities
            desc = fest["desc"]
            if cities:
                city_list_str = ", ".join(cities)
                if city_list_str not in desc:
                    desc = f"Affecting {city_list_str}. {desc}"

            signals.append(IngestedSignal(
                source_name="festival_calendar", source_type="api", category="festival",
                title=f"{fest['name']} 2026",
                description=desc,
                city="All India" if cities else None,
                state="India" if cities else None,
                event_start_date=fest_date,
                event_end_date=fest_date + timedelta(days=2),
                expected_impact_pct=fest["impact"],
                confidence=0.90,
                signal_strength=9,
                source_name_display="Festival Calendar",
                source_url="https://www.calendarific.com",
                source_logo_url="https://calendarific.com/favicon.ico",
                raw_data={"source": "festival_calendar_2026", "days_until": days_until},
            ))

        return signals

    # ------------------------------------------------------------------
    # Google News RSS
    # ------------------------------------------------------------------

    async def _fetch_google_news_festivals(self) -> list[IngestedSignal]:
        """Fetch Google News RSS for Indian festival and event news."""
        url = "https://news.google.com/rss/search?q=India+festival+2026+celebration+event&hl=en-IN&gl=IN&ceid=IN:en"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
        )
        response.raise_for_status()

        feed = feedparser.parse(response.text)
        signals: list[IngestedSignal] = []

        # Collect article URLs for og:image fetching
        article_urls: list[str] = []
        filtered_entries: list[tuple[Any, str | None]] = []

        for entry in feed.entries[:15]:
            title = (entry.get("title") or "").strip()
            if not title:
                continue
            if not any(kw in title.lower() for kw in
                       ("festival", "diwali", "holi", "eid", "navratri", "puja", "mela",
                        "yatra", "celebration", "carnival", "event")):
                continue

            link = entry.get("link") or ""
            city = self._extract_city(title + " " + (entry.get("summary") or ""))
            pub_date = self._parse_rss_date(entry.get("published"))
            filtered_entries.append((entry, city))

            if link and ("://" in link):
                article_urls.append(link)

        # Fetch og:image for all article pages concurrently (max 10 concurrent)
        sem = asyncio.Semaphore(10)

        async def _fetch_image(article_url: str) -> str | None:
            async with sem:
                return await fetch_og_image(article_url, client=self._client)

        image_tasks = [asyncio.ensure_future(_fetch_image(url)) for url in article_urls]
        image_results = await asyncio.gather(*image_tasks)
        image_by_url = dict(zip(article_urls, image_results))

        for entry, city in filtered_entries:
            title = (entry.get("title") or "").strip()
            link = entry.get("link") or ""
            pub_date = self._parse_rss_date(entry.get("published"))
            og_img = image_by_url.get(link)

            signals.append(IngestedSignal(
                source_name="festival_calendar", source_type="rss", category="festival",
                title=title[:300],
                description=(entry.get("summary") or "")[:400] or None,
                url=link,
                image_url=og_img,
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=3)) if pub_date else None,
                expected_impact_pct=15.0,
                confidence=0.65,
                signal_strength=6,
                source_name_display="Google News",
                source_url="https://news.google.com",
                source_logo_url="https://news.google.com/favicon.ico",
                raw_data={"source": "google_news_rss"},
            ))

        return signals

    # ------------------------------------------------------------------
    # NewsAPI
    # ------------------------------------------------------------------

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

            source_meta = article.get("source", {}) or {}
            source_name = source_meta.get("name") or "News"
            article_url = article.get("url") or ""

            signals.append(IngestedSignal(
                source_name="festival_calendar", source_type="api", category=cat,
                title=title[:300],
                description=(article.get("description") or "")[:400] or None,
                url=article_url,
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=2)) if pub_date else None,
                expected_impact_pct=14.0,
                confidence=0.60,
                signal_strength=5,
                source_name_display=source_name,
                source_url=article_url,
                source_logo_url=None,
                raw_data={"source": source_name},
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
