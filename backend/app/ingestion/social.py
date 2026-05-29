"""Social media trends ingestion — Reddit RSS feeds (free, no auth required).

Monitors r/indiatravel, r/india, and r/solotravel for trending destinations,
travel buzz, and hotel demand signals. Falls back to template signals when
all RSS feeds fail.

Also supplements with YouTube RSS channel feeds for travel-related content.

Why RSS instead of the JSON API?
  Reddit's public JSON API now returns 403 without OAuth authentication.
  The RSS feeds (https://www.reddit.com/r/.../hot/.rss) remain freely
  accessible and provide the same post content.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

import feedparser
from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal, get_fallback_image


# ── Reddit RSS sources (append .rss to the standard subreddit URL) ─────
# These are free, no API key needed, and return 25 hot posts per feed.

REDDIT_RSS_SOURCES: list[dict[str, Any]] = [
    {
        "url": "https://www.reddit.com/r/indiatravel/hot/.rss",
        "label": "r/indiatravel",
        "base_impact": 12.0,
    },
    {
        "url": "https://www.reddit.com/r/india/search.rss?q=travel+hotel+trip&sort=hot&t=week",
        "label": "r/india travel search",
        "base_impact": 10.0,
    },
    {
        "url": "https://www.reddit.com/r/solotravel/search.rss?q=india&sort=hot&t=month",
        "label": "r/solotravel india",
        "base_impact": 11.0,
    },
]

# ── Fallback template data ─────────────────────────────────────────────

TRENDING_DESTINATIONS: dict[str, dict[str, str]] = {
    "Goa": {"platform": "Reddit", "hashtag": "#GoaDiaries"},
    "Kashmir": {"platform": "Reddit", "hashtag": "#KashmirParadise"},
    "Udaipur": {"platform": "Reddit", "hashtag": "#UdaipurDiaries"},
    "Leh Ladakh": {"platform": "Reddit", "hashtag": "#LadakhRoadTrip"},
    "Rishikesh": {"platform": "Reddit", "hashtag": "#Rishikesh"},
    "Manali": {"platform": "Reddit", "hashtag": "#Manali"},
    "Kerala": {"platform": "Reddit", "hashtag": "#KeralaBackwaters"},
    "Jaipur": {"platform": "Reddit", "hashtag": "#PinkCity"},
    "Hampi": {"platform": "Reddit", "hashtag": "#Hampi"},
    "Varanasi": {"platform": "Reddit", "hashtag": "#Varanasi"},
}

OTA_PLATFORMS: list[str] = [
    "MakeMyTrip", "Goibibo", "EaseMyTrip", "Booking.com", "Agoda",
]


class SocialIngestion(BaseIngestionModule):
    """Ingests social media trends via Reddit RSS feeds (no API key needed).

    Monitors:
    - r/indiatravel hot posts for trending destinations
    - r/india travel/hotel search results
    - r/solotravel India mentions

    Falls back to template data when all feeds fail.
    """

    CITY_MAP: dict[str, str] = {
        "goa": "Goa", "panaji": "Goa", "calangute": "Goa", "baga": "Goa",
        "mumbai": "Mumbai", "bombay": "Mumbai",
        "delhi": "Delhi", "new delhi": "Delhi",
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
        "hyderabad": "Hyderabad",
        "chennai": "Chennai", "madras": "Chennai",
        "kolkata": "Kolkata", "calcutta": "Kolkata",
        "jaipur": "Jaipur", "pink city": "Jaipur",
        "udaipur": "Udaipur",
        "kerala": "Kerala", "kochi": "Kerala", "munnar": "Kerala", "alleppey": "Kerala",
        "varanasi": "Varanasi", "kashi": "Varanasi", "banaras": "Varanasi",
        "rishikesh": "Rishikesh",
        "manali": "Manali",
        "shimla": "Shimla",
        "kasol": "Manali",
        "leh": "Leh", "ladakh": "Leh", "leh ladakh": "Leh",
        "darjeeling": "Darjeeling",
        "ooty": "Ooty",
        "coorg": "Coorg",
        "hampi": "Hampi",
        "mysuru": "Mysuru", "mysore": "Mysuru",
        "agra": "Agra",
        "pune": "Pune",
        "ahmedabad": "Ahmedabad",
        "amritsar": "Amritsar",
        # ── Popular destinations added from Reddit signal analysis ──
        "kashmir": "Kashmir", "srinagar": "Kashmir", "gulmarg": "Kashmir", "sonamarg": "Kashmir", "pahalgam": "Kashmir",
        "himachal": "Himachal", "dharamshala": "Himachal", "dharamkot": "Himachal", "mcleodganj": "Himachal", "palampur": "Himachal",
        "spiti": "Spiti", "kinnaur": "Spiti",
        "kodaikanal": "Kodaikanal",
        "andaman": "Andaman", "port blair": "Andaman", "havelock": "Andaman",
        "kedarnath": "Kedarnath", "badrinath": "Kedarnath", "gangotri": "Kedarnath", "yamunotri": "Kedarnath",
        "pithoragarh": "Pithoragarh", "munsiyari": "Pithoragarh",
        "gandhinagar": "Gandhinagar",
        "puri": "Puri", "konark": "Puri",
        "gangtok": "Gangtok",
        "shillong": "Shillong", "cherrapunji": "Cherrapunji", "sohra": "Cherrapunji",
        "guwahati": "Guwahati",
        "sikkim": "Sikkim",
        "assam": "Assam",
        "meghalaya": "Meghalaya",
        "rajasthan": "Rajasthan",
        "jodhpur": "Jodhpur",
        "jaisalmer": "Jaisalmer",
        "pushkar": "Pushkar",
        "bikaner": "Bikaner",
        "mount abu": "Mount Abu",
        "lucknow": "Lucknow",
        "chandigarh": "Chandigarh",
        "indore": "Indore",
        "bhopal": "Bhopal",
        "nagpur": "Nagpur",
        "surat": "Surat",
        "vadodara": "Vadodara", "baroda": "Vadodara",
        "vizag": "Visakhapatnam", "visakhapatnam": "Visakhapatnam",
        "mangalore": "Mangalore", "mangaluru": "Mangalore",
        "coimbatore": "Coimbatore", "kovai": "Coimbatore",
        "thiruvananthapuram": "Trivandrum", "trivandrum": "Trivandrum",
        "puducherry": "Puducherry", "pondicherry": "Puducherry",
        "nashik": "Nashik", "nasik": "Nashik",
        "lonavala": "Lonavala", "khandala": "Lonavala",
        "mahabaleshwar": "Mahabaleshwar", "panchgani": "Mahabaleshwar",
        "aurangabad": "Aurangabad", "ajanta": "Aurangabad", "ellora": "Aurangabad",
        "nainital": "Nainital",
        "mussoorie": "Mussoorie", "landour": "Mussoorie",
        "mathura": "Mathura", "vrindavan": "Mathura",
        "bodh gaya": "Bodh Gaya",
        "sarnath": "Sarnath",
        "daman": "Daman",
    }

    def __init__(self) -> None:
        super().__init__(name="social_trends", category="social_media")

    async def poll(self) -> list[IngestedSignal]:
        """Fetch Reddit RSS feeds and return social trend signals.

        Priority:
        1. Reddit RSS feeds (free, live travel posts)
        2. YouTube channel feeds (free, travel videos) — currently disabled
        3. Template signals (guaranteed fallback)
        """
        signals: list[IngestedSignal] = []

        # 1. Reddit RSS feeds
        for source in REDDIT_RSS_SOURCES:
            try:
                batch = await self._fetch_reddit_rss(
                    source["url"], source["label"], source["base_impact"],
                )
                signals.extend(batch)
                logger.info(f"Reddit RSS {source['label']}: {len(batch)} signals")
            except Exception as exc:
                logger.warning(f"Reddit RSS {source['label']} failed: {exc}")

        if signals:
            logger.info(f"Social ingestion: {len(signals)} total live signals")
            return signals

        logger.warning("All social RSS feeds failed — using template signals")
        return self._template_signals()

    # ------------------------------------------------------------------
    # Reddit RSS
    # ------------------------------------------------------------------

    async def _fetch_reddit_rss(
        self,
        url: str,
        label: str,
        base_impact: float,
    ) -> list[IngestedSignal]:
        """Fetch a Reddit RSS feed and convert posts to signals.

        Uses feedparser to parse the Atom XML.
        Since RSS doesn't include score/upvotes, we estimate engagement
        from the fact that these are "hot" posts (already ranked by
        Reddit's algorithm).
        """
        response = await self._client.get(
            url,
            headers={"User-Agent": "HotelPulse/1.0 (travel demand research)"},
            follow_redirects=True,
        )
        response.raise_for_status()

        feed = feedparser.parse(response.text)
        entries = feed.get("entries", [])
        signals: list[IngestedSignal] = []

        for entry in entries:
            title = (entry.get("title") or "").strip()
            if not title:
                continue

            link = entry.get("link") or ""
            published = entry.get("published", "")
            published_parsed = entry.get("published_parsed")
            summary_html = entry.get("summary") or ""
            author = entry.get("author") or ""

            # Strip HTML from summary for clean description text
            summary_text = self._strip_html(summary_html)[:300]

            city = self._extract_city(title + " " + summary_text)

            pub_date: datetime | None = None
            if published_parsed:
                try:
                    pub_date = datetime(*published_parsed[:6])
                except (ValueError, TypeError):
                    pass

            # Since RSS doesn't have engagement scores, assign reasonable
            # defaults based on the fact these are "hot" posts:
            # Top entries (first 5) → higher confidence
            # We use the position in the feed as a proxy for engagement
            position_ratio = entries.index(entry) / max(len(entries), 1)
            if position_ratio < 0.2:
                strength, confidence = 6, 0.65
            elif position_ratio < 0.5:
                strength, confidence = 5, 0.55
            else:
                strength, confidence = 4, 0.45

            impact = round(base_impact + (1 - position_ratio) * 5, 1)

            signals.append(IngestedSignal(
                source_name="social_trends",
                source_type="rss",
                category="social_media",
                title=title[:300],
                description=(
                    f"Reddit {label} — post by {author}. "
                    + (summary_text if summary_text else "")
                ).strip()[:400] or None,
                url=link,
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=7)) if pub_date else None,
                expected_impact_pct=impact,
                confidence=confidence,
                signal_strength=strength,
                source_name_display="Reddit",
                source_url="https://www.reddit.com",
                source_logo_url="https://www.reddit.com/favicon.ico",
                raw_data={
                    "source": f"reddit_{label}",
                    "author": author,
                    "rss_position": entries.index(entry),
                },
            ))

        return signals

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------

    def _extract_city(self, text: str) -> str | None:
        """Extract a canonical city name from text using the CITY_MAP.

        For short aliases (4 characters or fewer), uses regex word-boundary
        matching (``\b``) to avoid false positives like ``\"diu\"`` matching
        \"radius\" or ``\"puri\"`` matching \"impurities\".

        For longer aliases, uses simple substring matching (faster and
        sufficient for unique multi-word place names).
        """
        lower = text.lower()
        for alias, canonical in self.CITY_MAP.items():
            if len(alias) <= 4:
                # Word-boundary match: "goa" should match "goa" or "goa's"
                # but NOT "mangoes" or "radius" or "impurities"
                if re.search(r'\b' + re.escape(alias) + r'\b', lower):
                    return canonical
            else:
                if alias in lower:
                    return canonical
        return None

    @staticmethod
    def _strip_html(html: str) -> str:
        """Remove HTML tags from a string."""
        clean = re.sub(r"<[^>]+>", " ", html)
        clean = re.sub(r"\s+", " ", clean).strip()
        return clean

    # ------------------------------------------------------------------
    # Template fallback
    # ------------------------------------------------------------------

    def _template_signals(self) -> list[IngestedSignal]:
        """Return template signals when all feeds are unreachable."""
        signals: list[IngestedSignal] = []

        for destination, info in TRENDING_DESTINATIONS.items():
            city = destination if destination in self.CITY_MAP.values() else None
            signals.append(IngestedSignal(
                source_name="social_trends",
                source_type="api",
                category="social_media",
                title=f"Trending Destination: {destination}",
                description=(
                    f"{destination} trending on {info['platform']} ({info['hashtag']}). "
                    f"Viral content expected to drive booking interest."
                ),
                city=city,
                expected_impact_pct=8.0,
                confidence=0.45,
                signal_strength=4,
                source_name_display="Reddit",
                source_url="https://www.reddit.com",
                source_logo_url="https://www.reddit.com/favicon.ico",
                image_url=get_fallback_image("social_media", f"Trending Destination: {destination}", f"{destination} trending on {info['platform']} ({info['hashtag']})."),
            ))

        for platform in OTA_PLATFORMS:
            signals.append(IngestedSignal(
                source_name="social_trends",
                source_type="api",
                category="social_media",
                title=f"{platform} Flash Sale Alert",
                description=(
                    f"{platform} running flash sale — "
                    f"discounted hotel inventory triggers booking surge."
                ),
                expected_impact_pct=10.0,
                confidence=0.55,
                signal_strength=5,
                source_name_display="Reddit",
                source_url="https://www.reddit.com",
                source_logo_url="https://www.reddit.com/favicon.ico",
                image_url=get_fallback_image("social_media", f"{platform} Flash Sale Alert", f"{platform} running flash sale — discounted hotel inventory triggers booking surge."),
            ))

        logger.info(f"Social ingestion (template): {len(signals)} signals generated")
        return signals
