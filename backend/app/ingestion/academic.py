"""Academic calendar ingestion — board exams, results, school holidays, convocations.

Drives family travel demand when schools close or exam results trigger
celebration trips. Uses a hardcoded academic calendar based on standard
Indian education board schedules (CBSE, ICSE, state boards).

Sources for real-time updates when API keys are available:
- NewsAPI for result announcement news
- Google News RSS for convocation/event news
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Any

import feedparser
from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal, get_fallback_image


# ── Academic calendar — standard Indian board schedules ───────────────────
# These are the standard annual schedules for major Indian education boards.
# Exact dates vary each year but the windows are stable.

ACADEMIC_CALENDAR: list[dict[str, Any]] = [
    # ── Board Exams ──────────────────────────────────────────────────────
    {
        "event": "CBSE Board Exams (Class 10 & 12)",
        "start_month": 2, "start_day": 15,
        "end_month": 3, "end_day": 31,
        "impact": 8.0,
        "detail": "CBSE board exams — families postpone travel during exam period.",
        "type": "exam",
    },
    {
        "event": "ICSE Board Exams (Class 10 & 12)",
        "start_month": 2, "start_day": 15,
        "end_month": 3, "end_day": 31,
        "impact": 8.0,
        "detail": "ICSE board exams — reduced travel during exam period.",
        "type": "exam",
    },
    {
        "event": "State Board Exams (All States)",
        "start_month": 3, "start_day": 1,
        "end_month": 4, "end_day": 15,
        "impact": 10.0,
        "detail": "State board exams across all Indian states — significant nationwide reduction in leisure travel.",
        "type": "exam",
    },
    # ── Results & Celebrations ───────────────────────────────────────────
    {
        "event": "CBSE Board Results Announced",
        "start_month": 5, "start_day": 1,
        "end_month": 5, "end_day": 15,
        "impact": 15.0,
        "detail": "CBSE results out — celebration trips and family vacations surge.",
        "type": "result",
    },
    {
        "event": "ICSE Board Results Announced",
        "start_month": 5, "start_day": 10,
        "end_month": 5, "end_day": 20,
        "impact": 14.0,
        "detail": "ICSE results out — family celebration travel begins.",
        "type": "result",
    },
    {
        "event": "State Board Results Announced",
        "start_month": 5, "start_day": 15,
        "end_month": 6, "end_day": 15,
        "impact": 18.0,
        "detail": "State board results across India — massive celebration travel to hill stations and leisure destinations.",
        "type": "result",
    },
    # ── School Holidays ──────────────────────────────────────────────────
    {
        "event": "Summer Holidays Begin",
        "start_month": 4, "start_day": 1,
        "end_month": 4, "end_day": 15,
        "impact": 22.0,
        "detail": "Summer holidays begin across North India — family travel to hill stations and vacation spots peaks.",
        "type": "holiday",
    },
    {
        "event": "Summer Holidays (South India)",
        "start_month": 4, "start_day": 15,
        "end_month": 5, "end_day": 31,
        "impact": 20.0,
        "detail": "Summer holidays in South India — peak family travel to Ooty, Kodaikanal, Munnar, and beaches.",
        "type": "holiday",
    },
    {
        "event": "Autumn Break (Dussehra Holidays)",
        "start_month": 10, "start_day": 1,
        "end_month": 10, "end_day": 10,
        "impact": 18.0,
        "detail": "Dussehra school holidays — short getaway window drives regional leisure bookings.",
        "type": "holiday",
    },
    {
        "event": "Winter Holidays Begin",
        "start_month": 12, "start_day": 20,
        "end_month": 12, "end_day": 31,
        "impact": 25.0,
        "detail": "Winter school holidays — families travel for Christmas-New Year, hill stations and Goa peak.",
        "type": "holiday",
    },
    # ── University Convocations ──────────────────────────────────────────
    {
        "event": "University Convocation Season (North India)",
        "start_month": 3, "start_day": 15,
        "end_month": 4, "end_day": 30,
        "impact": 12.0,
        "detail": "Convocation season in North Indian universities — family travel to Delhi, Chandigarh, Lucknow.",
        "type": "convocation",
    },
    {
        "event": "University Convocation Season (South India)",
        "start_month": 4, "start_day": 1,
        "end_month": 5, "end_day": 15,
        "impact": 12.0,
        "detail": "Convocation season in South Indian universities — family travel to Bengaluru, Chennai, Hyderabad.",
        "type": "convocation",
    },
    # ── Entrance Exam Seasons ────────────────────────────────────────────
    {
        "event": "JEE / NEET / CUET Exam Season",
        "start_month": 4, "start_day": 15,
        "end_month": 5, "end_day": 31,
        "impact": 5.0,
        "detail": "National entrance exams — thousands of students travel to exam centres across cities.",
        "type": "exam",
    },
    {
        "event": "JEE / NEET Results Announced",
        "start_month": 6, "start_day": 1,
        "end_month": 6, "end_day": 30,
        "impact": 14.0,
        "detail": "JEE/NEET results — celebration travel and coaching centre relocations drive bookings.",
        "type": "result",
    },
    # ── College Orientation & New Session ────────────────────────────────
    {
        "event": "New Academic Session Begins — College Freshers",
        "start_month": 7, "start_day": 15,
        "end_month": 8, "end_day": 15,
        "impact": 10.0,
        "detail": "College freshers move to campuses — families accompany, hotel bookings in college towns surge.",
        "type": "orientation",
    },
]


class AcademicIngestion(BaseIngestionModule):
    """Ingests academic calendar demand signals.

    Tracks school holidays, board exam periods, result announcements,
    convocations, entrance exam seasons, and college orientation periods.

    Supplements the hardcoded calendar with live NewsAPI/RSS results
    when API keys are available.
    """

    EXAM_CITIES: list[str] = [
        "Delhi", "Mumbai", "Bengaluru", "Chennai", "Hyderabad",
        "Kolkata", "Pune", "Ahmedabad", "Chandigarh", "Lucknow",
    ]

    HILL_STATIONS: list[str] = [
        "Shimla", "Manali", "Mussoorie", "Nainital", "Darjeeling",
        "Ooty", "Munnar", "Coorg",
    ]

    BEACH_DESTINATIONS: list[str] = ["Goa", "Kerala", "Pondicherry"]

    COLLEGE_TOWNS: list[str] = [
        "Bengaluru", "Pune", "Delhi", "Hyderabad", "Chennai",
        "Mumbai", "Kolkata", "Chandigarh", "Lucknow", "Indore",
    ]

    def __init__(self) -> None:
        super().__init__(name="academic_calendar", category="academic")
        self._newsapi_key: str | None = settings.NEWSAPI_KEY

    async def poll(self) -> list[IngestedSignal]:
        """Generate academic calendar signals for the current date."""
        now = datetime.utcnow()
        signals: list[IngestedSignal] = []

        for entry in ACADEMIC_CALENDAR:
            # Check if current date falls in this academic event window
            try:
                window_start = datetime(
                    now.year, entry["start_month"], entry["start_day"],
                )
                window_end = datetime(
                    now.year, entry["end_month"], entry["end_day"],
                )
                if window_end < window_start:
                    window_end = window_end.replace(year=now.year + 1)
            except (ValueError, TypeError):
                continue

            if not (window_start <= now <= window_end):
                continue

            cities = self._affected_cities(entry["type"])
            evt_type = entry["type"]

            for city in cities:
                signals.append(IngestedSignal(
                    source_name="academic_calendar",
                    source_type="web_scrape",
                    category="academic",
                    title=f"{entry['event']} — {city}",
                    description=entry["detail"],
                    city=city,
                    country="India",
                    event_start_date=window_start,
                    event_end_date=window_end,
                    expected_impact_pct=entry["impact"],
                    confidence=0.80,
                    signal_strength=7,
                    source_name_display="Academic Calendar",
                    source_url="https://www.cbse.gov.in",
                    source_logo_url="https://www.cbse.gov.in/favicon.ico",
                    image_url=get_fallback_image(
                        "academic", entry["event"], entry["detail"], city,
                    ),
                    raw_data={
                        "source": "academic_calendar",
                        "event_type": evt_type,
                    },
                ))

        if signals:
            logger.info(f"Academic calendar: {len(signals)} signal(s) for {now.strftime('%b %d')}")
        else:
            logger.info("Academic calendar: no active events this period")

        # Supplement with live news for result announcements
        if self._newsapi_key:
            try:
                news_signals = await self._fetch_result_news()
                signals.extend(news_signals)
                logger.info(f"Academic news: {len(news_signals)} signals")
            except Exception as exc:
                logger.warning(f"Academic news fetch failed: {exc}")

        return signals

    def _affected_cities(self, event_type: str) -> list[str]:
        if event_type == "holiday":
            return self.HILL_STATIONS + self.BEACH_DESTINATIONS
        elif event_type == "result":
            return self.HILL_STATIONS + self.BEACH_DESTINATIONS
        elif event_type == "convocation":
            return self.COLLEGE_TOWNS
        elif event_type == "exam":
            return self.EXAM_CITIES
        elif event_type == "orientation":
            return self.COLLEGE_TOWNS
        return self.EXAM_CITIES

    async def _fetch_result_news(self) -> list[IngestedSignal]:
        """Fetch NewsAPI articles about exam results and academic events."""
        url = "https://newsapi.org/v2/everything"
        params: dict[str, str | int] = {
            "q": "CBSE result OR board exam result 2026 OR JEE result OR NEET result OR university convocation",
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
            desc = (article.get("description") or "")[:400] or None

            source_meta = article.get("source", {}) or {}
            source_name = source_meta.get("name") or "News"

            signals.append(IngestedSignal(
                source_name="academic_calendar",
                source_type="api",
                category="academic",
                title=title[:300],
                description=desc,
                url=article.get("url"),
                city=None,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=3)) if pub_date else None,
                expected_impact_pct=10.0,
                confidence=0.55,
                signal_strength=5,
                source_name_display=source_name,
                source_url=article.get("url"),
                source_logo_url=None,
                image_url=(article.get("urlToImage") or "").strip() or None,
                raw_data={"source": source_name},
            ))

        return signals

    @staticmethod
    def _parse_iso_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            return None
