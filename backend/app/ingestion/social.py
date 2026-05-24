"""Social media trends ingestion — Reddit JSON API (free, no auth required).

Monitors r/indiatravel, r/india, and r/solotravel for trending destinations,
travel buzz, and hotel demand signals. Falls back to templates when Reddit
is unreachable.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal


class SocialIngestion(BaseIngestionModule):
    """Ingests social media trends via Reddit JSON API (no API key needed).

    Monitors:
    - r/indiatravel hot posts for trending destinations
    - r/india travel/hotel search results
    - r/solotravel India mentions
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
        "leh": "Leh", "ladakh": "Leh",
        "darjeeling": "Darjeeling",
        "ooty": "Ooty",
        "coorg": "Coorg",
        "hampi": "Bengaluru",
        "mysuru": "Mysuru", "mysore": "Mysuru",
        "agra": "Agra",
        "pune": "Pune",
        "ahmedabad": "Ahmedabad",
        "amritsar": "Amritsar",
    }

    REDDIT_SOURCES: list[dict[str, Any]] = [
        {
            "url": "https://www.reddit.com/r/indiatravel/hot.json?limit=25",
            "label": "r/indiatravel",
            "base_impact": 10.0,
        },
        {
            "url": "https://www.reddit.com/r/india/search.json?q=travel+hotel+trip&sort=hot&limit=20",
            "label": "r/india travel",
            "base_impact": 8.0,
        },
        {
            "url": "https://www.reddit.com/r/solotravel/search.json?q=india&sort=hot&limit=15",
            "label": "r/solotravel india",
            "base_impact": 9.0,
        },
    ]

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

    def __init__(self) -> None:
        super().__init__(name="social_trends", category="social_media")

    async def poll(self) -> list[IngestedSignal]:
        """Fetch Reddit travel posts and return social trend signals."""
        signals: list[IngestedSignal] = []

        for source in self.REDDIT_SOURCES:
            try:
                batch = await self._fetch_reddit(
                    source["url"], source["label"], source["base_impact"]
                )
                signals.extend(batch)
                logger.info(f"Reddit {source['label']}: {len(batch)} signals")
            except Exception as exc:
                logger.warning(f"Reddit {source['label']} failed: {exc}")

        if signals:
            logger.info(f"Social ingestion (Reddit): {len(signals)} signals")
            return signals

        logger.warning("All Reddit sources failed — using template social signals")
        return self._template_signals()

    async def _fetch_reddit(
        self,
        url: str,
        label: str,
        base_impact: float,
    ) -> list[IngestedSignal]:
        """Fetch a Reddit JSON listing and convert posts to signals."""
        response = await self._client.get(
            url,
            headers={"User-Agent": "HotelPulse/1.0 (travel demand research)"},
            follow_redirects=True,
        )
        response.raise_for_status()
        data = response.json()

        posts = data.get("data", {}).get("children", [])
        signals: list[IngestedSignal] = []

        for child in posts:
            post = child.get("data", {})
            title = (post.get("title") or "").strip()
            if not title:
                continue

            selftext = (post.get("selftext") or "")[:300]
            score = int(post.get("score") or 0)
            num_comments = int(post.get("num_comments") or 0)
            created_utc = post.get("created_utc")
            post_url = post.get("url") or post.get("permalink")
            if post_url and post_url.startswith("/r/"):
                post_url = f"https://www.reddit.com{post_url}"

            city = self._extract_city(title + " " + selftext)

            pub_date: datetime | None = None
            if created_utc:
                try:
                    pub_date = datetime.utcfromtimestamp(float(created_utc))
                except (ValueError, TypeError):
                    pass

            strength, confidence, impact = self._score_to_metrics(
                score, num_comments, base_impact
            )

            signals.append(IngestedSignal(
                source_name="social_trends",
                source_type="rss",
                category="social_media",
                title=title[:300],
                description=(
                    f"Reddit {label} — {score} upvotes, {num_comments} comments. "
                    + (selftext[:200] if selftext else "")
                ).strip()[:400] or None,
                url=post_url,
                city=city,
                event_start_date=pub_date,
                event_end_date=(pub_date + timedelta(days=7)) if pub_date else None,
                expected_impact_pct=impact,
                confidence=confidence,
                signal_strength=strength,
                raw_data={
                    "source": f"reddit_{label}",
                    "score": score,
                    "num_comments": num_comments,
                },
            ))

        return signals

    def _extract_city(self, text: str) -> str | None:
        lower = text.lower()
        for alias, canonical in self.CITY_MAP.items():
            if alias in lower:
                return canonical
        return None

    @staticmethod
    def _score_to_metrics(
        score: int, num_comments: int, base_impact: float
    ) -> tuple[int, float, float]:
        """Convert Reddit post engagement into signal strength, confidence, impact."""
        engagement = score + num_comments * 2

        if engagement >= 1000:
            strength, confidence = 9, 0.82
        elif engagement >= 300:
            strength, confidence = 7, 0.72
        elif engagement >= 50:
            strength, confidence = 5, 0.60
        elif engagement >= 10:
            strength, confidence = 4, 0.50
        else:
            strength, confidence = 3, 0.40

        impact = round(min(base_impact * 1.5, base_impact + (engagement / 200)), 1)
        return strength, confidence, impact

    def _template_signals(self) -> list[IngestedSignal]:
        """Return template signals when Reddit is unreachable."""
        signals: list[IngestedSignal] = []

        for destination, info in self.TRENDING_DESTINATIONS.items():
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
            ))

        for platform in self.OTA_PLATFORMS:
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
            ))

        logger.info(f"Social ingestion (template): {len(signals)} signals generated")
        return signals
