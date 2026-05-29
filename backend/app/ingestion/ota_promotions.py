"""OTA/travel promotion ingestion — monitors travel sale announcements.

OTA flash sales (MakeMyTrip, Goibibo, Booking.com Genius Week, etc.)
create artificial demand spikes as consumers book aggressively during
discount windows. Uses Google News RSS to detect sale announcements.

Sources (all free):
- Google News RSS for OTA/travel sale news
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import feedparser
from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal, get_fallback_image


# Known OTA sale windows (approximate — exact dates vary yearly)
OTA_SALE_CALENDAR: list[dict[str, Any]] = [
    {"platform": "MakeMyTrip", "sale": "MMT Independence Day Sale",   "month": 8,  "impact": 18.0, "desc": "MakeMyTrip Independence Day sale — flash discounts on hotels nationwide."},
    {"platform": "MakeMyTrip", "sale": "MMT Republic Day Sale",       "month": 1,  "impact": 16.0, "desc": "MakeMyTrip Republic Day sale — major hotel booking surge."},
    {"platform": "MakeMyTrip", "sale": "MMT End of Season Sale",      "month": 3,  "impact": 14.0, "desc": "MakeMyTrip end of season sale — discounted summer bookings."},
    {"platform": "Goibibo",     "sale": "Goibibo Flash Sale",          "month": 9,  "impact": 15.0, "desc": "Goibibo flash sale — weekend travel bookings driven by deep discounts."},
    {"platform": "Goibibo",     "sale": "Goibibo Great Indian Sale",   "month": 2,  "impact": 16.0, "desc": "Goibibo Great Indian Sale — massive hotel and flight discounts."},
    {"platform": "Goibibo",     "sale": "Goibibo Monsoon Sale",        "month": 7,  "impact": 12.0, "desc": "Goibibo monsoon sale — discounted hotel stays for lean season."},
    {"platform": "EaseMyTrip",  "sale": "EaseMyTrip Festive Sale",     "month": 10, "impact": 14.0, "desc": "EaseMyTrip festive season sale — Diwali and Dussehra travel bookings."},
    {"platform": "EaseMyTrip",  "sale": "EaseMyTrip Summer Sale",      "month": 4,  "impact": 12.0, "desc": "EaseMyTrip summer sale — family vacation bookings surge."},
    {"platform": "Booking.com", "sale": "Booking.com Genius Week",     "month": 3,  "impact": 20.0, "desc": "Booking.com Genius Week — 25% off stays for Genius members drives international bookings to India."},
    {"platform": "Booking.com", "sale": "Booking.com End of Summer",   "month": 9,  "impact": 15.0, "desc": "Booking.com end of summer promotion — last-minute leisure bookings."},
    {"platform": "Agoda",       "sale": "Agoda Flash Sale",            "month": 6,  "impact": 12.0, "desc": "Agoda flash sale — Southeast Asian tourists book Indian hotels."},
    {"platform": "Agoda",       "sale": "Agoda Year-End Sale",         "month": 12, "impact": 18.0, "desc": "Agoda year-end sale — New Year travel bookings peak."},
    {"platform": "Flipkart",    "sale": "Flipkart Big Billion Days Travel", "month": 10, "impact": 22.0, "desc": "Flipkart Big Billion Days — e-commerce travel vertical sees massive booking spike."},
    {"platform": "Amazon",      "sale": "Amazon Great Indian Sale Travel", "month": 6,  "impact": 18.0, "desc": "Amazon Great Indian Sale — travel bookings surge with deep hotel discounts."},
]


class OTAPromotionIngestion(BaseIngestionModule):
    """Ingests OTA/travel promotion demand signals.

    Tracks known OTA sale windows and supplements with live news
    for real-time flash sale announcements.

    The impact varies by platform reach — MakeMyTrip and Booking.com
    sales have the widest influence.
    """

    IMPACTED_CITIES: list[str] = [
        "Goa", "Manali", "Shimla", "Jaipur", "Udaipur", "Kerala",
        "Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Chennai",
        "Kolkata", "Rishikesh", "Ooty", "Coorg",
    ]

    def __init__(self) -> None:
        super().__init__(name="ota_promotions", category="business")

    async def poll(self) -> list[IngestedSignal]:
        """Generate OTA promotion signals."""
        signals: list[IngestedSignal] = []
        now = datetime.utcnow()
        current_month = now.month

        # 1. Calendar-based OTA sales
        for sale in OTA_SALE_CALENDAR:
            if sale["month"] != current_month:
                continue

            # Impact varies by city — metros and leisure destinations get full impact
            for city in self.IMPACTED_CITIES:
                city_impact = sale["impact"] * (1.0 if city in [
                    "Goa", "Manali", "Jaipur", "Kerala", "Udaipur",
                ] else 0.7)

                signals.append(IngestedSignal(
                    source_name="ota_promotions",
                    source_type="web_scrape",
                    category="business",
                    title=f"{sale['sale']} — {city}",
                    description=f"{sale['desc']} Expected booking surge in {city}.",
                    city=city,
                    country="India",
                    expected_impact_pct=round(city_impact, 1),
                    confidence=0.80,
                    signal_strength=7,
                    source_name_display=sale["platform"],
                    source_url=f"https://www.{sale['platform'].lower().replace(' ','')}.com",
                    source_logo_url=f"https://www.{sale['platform'].lower().replace(' ','')}.com/favicon.ico",
                    image_url=get_fallback_image(
                        "business", sale["sale"], sale["desc"], city,
                    ),
                    raw_data={
                        "source": "ota_promotions",
                        "platform": sale["platform"],
                        "sale_name": sale["sale"],
                    },
                ))

        # 2. Live news for flash/announced sales
        try:
            news_signals = await self._fetch_sale_news()
            signals.extend(news_signals)
            logger.info(f"OTA news: {len(news_signals)} signals")
        except Exception as exc:
            logger.warning(f"OTA news fetch failed: {exc}")

        if signals:
            logger.info(f"OTA promotions: {len(signals)} signal(s) for month {current_month}")

        return signals

    async def _fetch_sale_news(self) -> list[IngestedSignal]:
        """Fetch Google News RSS for travel sale announcements."""
        url = "https://news.google.com/rss/search?q=MakeMyTrip+sale+OR+Goibibo+sale+OR+Booking.com+sale+OR+travel+flash+sale+India&hl=en-IN&gl=IN&ceid=IN:en"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
        )
        response.raise_for_status()

        feed = feedparser.parse(response.text)
        signals: list[IngestedSignal] = []

        for entry in feed.entries[:10]:
            title = (entry.get("title") or "").strip()
            if not title:
                continue
            if not any(kw in title.lower() for kw in
                       ("makemytrip", "goibibo", "booking.com", "easemytrip",
                        "agoda", "sale", "discount", "flash", "deal")):
                continue

            pub_date = self._parse_rss_date(entry.get("published"))

            signals.append(IngestedSignal(
                source_name="ota_promotions",
                source_type="rss",
                category="business",
                title=title[:300],
                description=(entry.get("summary") or "")[:400] or None,
                url=entry.get("link"),
                city=None,
                expected_impact_pct=12.0,
                confidence=0.55,
                signal_strength=5,
                source_name_display="Google News",
                source_url="https://news.google.com",
                source_logo_url="https://news.google.com/favicon.ico",
                image_url=get_fallback_image("business", title, "", ""),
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
