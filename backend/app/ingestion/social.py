"""Social media trends ingestion — monitors X/Twitter for viral travel destinations.

Tracks travel-related hashtags and keywords to detect trending destinations,
influencer-driven booking surges, and OTA flash sale waves.

**Real API integration:** Uses X API v2_ (``GET /2/tweets/search/recent``) to
query travel hashtags and measure trend volume.

Falls back to template signals when ``TWITTER_BEARER_TOKEN`` is not configured.

.. _X API v2: https://docs.x.com/x-api/posts/search-recent-posts
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal


class SocialIngestion(BaseIngestionModule):
    """Ingests social media trends as demand signals.

    Monitors:
    - Viral destination content via trending travel hashtags
    - Influencer-driven travel spikes
    - OTA flash sale announcements
    """

    # Trending travel destinations and their associated hashtags
    TRENDING_DESTINATIONS: dict[str, dict[str, str]] = {
        "Goa": {"platform": "X", "hashtag": "#GoaDiaries"},
        "Kashmir": {"platform": "X", "hashtag": "#KashmirParadise"},
        "Udaipur": {"platform": "X", "hashtag": "#UdaipurDiaries"},
        "Leh Ladakh": {"platform": "X", "hashtag": "#LadakhRoadTrip"},
        "Rishikesh": {"platform": "X", "hashtag": "#Rishikesh"},
        "Manali": {"platform": "X", "hashtag": "#Manali"},
        "Kerala": {"platform": "X", "hashtag": "#KeralaBackwaters"},
        "Jaipur": {"platform": "X", "hashtag": "#PinkCity"},
        "Hampi": {"platform": "X", "hashtag": "#Hampi"},
        "Varanasi": {"platform": "X", "hashtag": "#Varanasi"},
    }

    # Additional broad travel queries
    TRAVEL_QUERIES: list[str] = [
        "#TravelIndia",
        "#IndiaTravel",
        "#WeekendGetaway India",
        "#SoloTravel India",
    ]

    # OTA platforms to monitor
    OTA_PLATFORMS: list[str] = [
        "MakeMyTrip", "Goibibo", "EaseMyTrip", "Booking.com", "Agoda",
    ]

    # Cities we can assign signals to (subset of destinations with known locations)
    SIGNAL_CITIES: set[str] = {
        "Goa", "Udaipur", "Manali", "Jaipur", "Kerala",
        "Rishikesh", "Varanasi", "Shimla", "Mumbai", "Delhi",
    }

    def __init__(self) -> None:
        super().__init__(name="social_trends", category="social_media")
        self._bearer_token: str | None = settings.TWITTER_BEARER_TOKEN

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def poll(self) -> list[IngestedSignal]:
        """Poll X/Twitter API and return trend-based signals.

        Uses the live API when ``TWITTER_BEARER_TOKEN`` is set, otherwise
        falls back to template signals.
        """
        if not self._bearer_token:
            logger.info("TWITTER_BEARER_TOKEN not set — using template social signals")
            return self._template_signals()

        signals: list[IngestedSignal] = []

        try:
            # 1. Query each destination hashtag
            for dest, info in self.TRENDING_DESTINATIONS.items():
                tag = info["hashtag"]
                tweets = await self._search_tweets(query=tag, max_results=30)
                if tweets:
                    signal = self._tweets_to_destination_signal(dest, tag, tweets)
                    if signal:
                        signals.append(signal)

            # 2. Query broad India travel hashtags
            for query in self.TRAVEL_QUERIES:
                tweets = await self._search_tweets(query=query, max_results=20)
                if tweets:
                    signal = self._tweets_to_trend_signal(query, tweets)
                    if signal:
                        signals.append(signal)

            # 3. Query OTA deal mentions
            for platform in self.OTA_PLATFORMS:
                tweets = await self._search_tweets(
                    query=f"({platform}) (deal OR sale OR offer OR discount) India hotel",
                    max_results=15,
                )
                if tweets:
                    signal = self._tweets_to_ota_signal(platform, tweets)
                    if signal:
                        signals.append(signal)

            logger.info(
                f"X API ingested {len(signals)} real social signals"
            )

        except Exception as exc:
            logger.warning(f"X API request failed ({exc}) — using template fallback")
            return self._template_signals()

        if not signals:
            logger.info("X API returned no results — using template fallback")
            return self._template_signals()

        return signals

    # ------------------------------------------------------------------
    # X API v2 calls
    # ------------------------------------------------------------------

    async def _search_tweets(
        self,
        query: str,
        max_results: int = 30,
    ) -> list[dict[str, Any]]:
        """Search recent tweets by query string.

        Uses ``GET /2/tweets/search/recent`` with Bearer Token auth.
        """
        url = "https://api.x.com/2/tweets/search/recent"
        params: dict[str, str | int] = {
            "query": query,
            "max_results": min(max_results, 100),
            "tweet.fields": "created_at,public_metrics",
        }
        headers: dict[str, str] = {
            "Authorization": f"Bearer {self._bearer_token}",
        }

        response = await self._client.get(url, params=params, headers=headers)
        response.raise_for_status()
        data = response.json()

        if "data" not in data or "meta" not in data:
            return []

        return data["data"]

    # ------------------------------------------------------------------
    # Tweets → Signal mapping
    # ------------------------------------------------------------------

    def _tweets_to_destination_signal(
        self,
        destination: str,
        hashtag: str,
        tweets: list[dict[str, Any]],
    ) -> IngestedSignal | None:
        """Convert a batch of hashtag tweets into a destination trend signal."""
        if not tweets:
            return None

        # Measure engagement — sum likes + retweets + replies if available
        total_engagement = self._sum_engagement(tweets)
        tweet_count = len(tweets)
        recency = self._avg_recency_minutes(tweets)

        # Estimate trend strength (1-10)
        strength = min(10, max(1, int(tweet_count / 5) + int(total_engagement / 100)))
        confidence = min(0.85, 0.30 + (tweet_count / 50) + (total_engagement / 500))

        # Higher impact for more engaged trends
        impact = min(15.0, 5.0 + (total_engagement / 200) + (tweet_count / 5))

        city = destination if destination in self.SIGNAL_CITIES else None

        return IngestedSignal(
            source_name="social_trends",
            source_type="api",
            category="social_media",
            title=f"Trending Destination: {destination}",
            description=(
                f"{hashtag} trending on X with {tweet_count} recent posts "
                f"({total_engagement:.0f} total engagements). "
                f"Viral content expected to drive booking interest."
            ),
            city=city,
            expected_impact_pct=round(impact, 1),
            confidence=round(confidence, 2),
            signal_strength=strength,
            raw_data={
                "hashtag": hashtag,
                "tweet_count": tweet_count,
                "total_engagement": total_engagement,
                "source": "x_api",
            },
        )

    def _tweets_to_trend_signal(
        self,
        query: str,
        tweets: list[dict[str, Any]],
    ) -> IngestedSignal | None:
        """Convert a batch of general travel query tweets into a trend signal."""
        if not tweets:
            return None

        total_engagement = self._sum_engagement(tweets)
        tweet_count = len(tweets)

        impact = min(10.0, 3.0 + (tweet_count / 10) + (total_engagement / 300))
        strength = min(8, max(1, int(tweet_count / 8)))
        confidence = min(0.75, 0.25 + (tweet_count / 60))

        return IngestedSignal(
            source_name="social_trends",
            source_type="api",
            category="social_media",
            title=f"Travel Trend: {query}",
            description=(
                f"Travel trend '{query}' active on X with {tweet_count} recent posts. "
                f"Indicates growing interest in India travel."
            ),
            expected_impact_pct=round(impact, 1),
            confidence=round(confidence, 2),
            signal_strength=strength,
            raw_data={
                "query": query,
                "tweet_count": tweet_count,
                "total_engagement": total_engagement,
                "source": "x_api",
            },
        )

    def _tweets_to_ota_signal(
        self,
        platform: str,
        tweets: list[dict[str, Any]],
    ) -> IngestedSignal | None:
        """Convert OTA deal tweets into a flash-sale signal."""
        if not tweets:
            return None

        total_engagement = self._sum_engagement(tweets)
        tweet_count = len(tweets)

        impact = min(12.0, 6.0 + (tweet_count / 8))
        strength = min(7, max(2, int(tweet_count / 5)))
        confidence = min(0.70, 0.40 + (tweet_count / 40))

        return IngestedSignal(
            source_name="social_trends",
            source_type="api",
            category="social_media",
            title=f"{platform} Flash Sale Alert",
            description=(
                f"{platform} deal mentions trending on X — {tweet_count} posts detected. "
                f"Discounted hotel inventory could trigger a booking surge."
            ),
            expected_impact_pct=round(impact, 1),
            confidence=round(confidence, 2),
            signal_strength=strength,
            raw_data={
                "platform": platform,
                "tweet_count": tweet_count,
                "total_engagement": total_engagement,
                "source": "x_api",
            },
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _sum_engagement(tweets: list[dict[str, Any]]) -> float:
        """Sum public metrics across a batch of tweets."""
        total = 0.0
        for t in tweets:
            metrics = t.get("public_metrics", {})
            total += (
                metrics.get("like_count", 0)
                + metrics.get("retweet_count", 0)
                + metrics.get("reply_count", 0)
                + metrics.get("quote_count", 0)
            )
        return total

    @staticmethod
    def _avg_recency_minutes(tweets: list[dict[str, Any]]) -> float:
        """Calculate average minutes since posting for a batch of tweets."""
        now = datetime.now(timezone.utc)
        total_minutes = 0.0
        count = 0

        for t in tweets:
            created = t.get("created_at")
            if created:
                try:
                    posted = datetime.fromisoformat(created.replace("Z", "+00:00"))
                    total_minutes += (now - posted).total_seconds() / 60
                    count += 1
                except (ValueError, TypeError):
                    continue

        return total_minutes / count if count > 0 else 0.0

    # ------------------------------------------------------------------
    # Template fallback
    # ------------------------------------------------------------------

    def _template_signals(self) -> list[IngestedSignal]:
        """Return template signals when the API is unavailable."""
        signals: list[IngestedSignal] = []

        for destination, info in self.TRENDING_DESTINATIONS.items():
            city = destination if destination in self.SIGNAL_CITIES else None
            signals.append(
                IngestedSignal(
                    source_name="social_trends",
                    source_type="api",
                    category="social_media",
                    title=f"Trending Destination: {destination}",
                    description=(
                        f"{destination} trending on {info['platform']} ({info['hashtag']}). "
                        f"Viral content expected to drive booking interest in the coming weeks."
                    ),
                    city=city,
                    expected_impact_pct=8.0,
                    confidence=0.45,
                    signal_strength=4,
                )
            )

        for platform in self.OTA_PLATFORMS:
            signals.append(
                IngestedSignal(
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
                )
            )

        logger.info(f"Social ingestion (template): {len(signals)} signals generated")
        return signals
