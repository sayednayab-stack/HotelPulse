"""News ingestion module — monitors NewsAPI.org for demand-relevant events.

Covers business conferences, infrastructure announcements, geopolitical events,
and other news-driven demand triggers.

**Real API integration:** Uses NewsAPI_ (``/v2/top-headlines`` for breaking
business news in India, ``/v2/everything`` for keyword-based event discovery).

Falls back to template signals when ``NEWSAPI_KEY`` is not configured.

.. _NewsAPI: https://newsapi.org/docs
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal


class NewsIngestion(BaseIngestionModule):
    """Ingests news articles as demand signals.

    Monitors:
    - Business conferences and MICE events
    - Infrastructure announcements (new airports, highways)
    - Political events (summits, elections)
    - Geopolitical developments
    - Natural disaster alerts
    """

    # Key Indian cities for MICE and business travel
    MICE_CITIES: list[str] = [
        "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi", "Noida",
        "Gurugram", "Chennai", "Kolkata", "Ahmedabad",
    ]

    # Convention centres to track
    CONVENTION_CENTRES: list[str] = [
        "Bharat Mandapam", "Yashobhoomi", "HICC Hyderabad", "BIEC Bengaluru",
        "Jio Convention Centre", "NESCO Mumbai", "CODISSIA Coimbatore",
    ]

    def __init__(self) -> None:
        super().__init__(name="news_monitor", category="business")
        self._api_key: str | None = settings.NEWSAPI_KEY

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def poll(self) -> list[IngestedSignal]:
        """Poll NewsAPI and return event-related signals.

        Uses the live API when ``NEWSAPI_KEY`` is set, otherwise falls back
        to template data so the system always returns something useful.
        """
        if not self._api_key:
            logger.info("NEWSAPI_KEY not set — using template news signals")
            return self._template_signals()

        signals: list[IngestedSignal] = []

        try:
            # 1. Top headlines — India business news (fast, cheap query)
            business = await self._fetch_top_headlines(
                country="in",
                category="business",
                max_articles=20,
            )
            signals.extend(business)

            # 2. Event-specific searches — conferences & summits
            events = await self._search_news(
                query="India AND (conference OR expo OR summit OR exhibition)",
                days_back=30,
                max_articles=15,
            )
            for hit in events:
                hit.category = "corporate"
            signals.extend(events)

            # 3. Infrastructure news
            infra = await self._search_news(
                query="India AND (airport OR highway OR expressway OR metro OR railway)",
                days_back=14,
                max_articles=10,
            )
            for hit in infra:
                hit.category = "infrastructure"
            signals.extend(infra)

            # 4. Geopolitical / diplomatic
            geo = await self._search_news(
                query="India AND (summit OR delegation OR diplomatic OR bilateral OR G20)",
                days_back=14,
                max_articles=10,
            )
            for hit in geo:
                hit.category = "geopolitical"
            signals.extend(geo)

            logger.info(
                f"NewsAPI ingested {len(signals)} real signals"
            )

        except Exception as exc:
            logger.warning(f"NewsAPI request failed ({exc}) — using template fallback")
            return self._template_signals()

        if not signals:
            logger.info("NewsAPI returned no results — using template fallback")
            return self._template_signals()

        return signals

    # ------------------------------------------------------------------
    # NewsAPI calls
    # ------------------------------------------------------------------

    async def _fetch_top_headlines(
        self,
        country: str = "in",
        category: str = "business",
        max_articles: int = 20,
    ) -> list[IngestedSignal]:
        """Fetch top headlines for a country + category.

        Uses ``/v2/top-headlines`` endpoint.
        """
        url = "https://newsapi.org/v2/top-headlines"
        params: dict[str, str | int] = {
            "country": country,
            "category": category,
            "pageSize": min(max_articles, 100),
            "apiKey": self._api_key,  # type: ignore[assignment]
        }

        response = await self._client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        if data.get("status") != "ok":
            logger.warning(f"NewsAPI error: {data.get('message', 'unknown')}")
            return []

        return self._articles_to_signals(
            articles=data.get("articles", []),
            default_category="business",
            source_type="api",
        )

    async def _search_news(
        self,
        query: str,
        days_back: int = 30,
        max_articles: int = 15,
    ) -> list[IngestedSignal]:
        """Search news articles by keyword.

        Uses ``/v2/everything`` endpoint with date filtering.
        """
        from_date = (datetime.utcnow() - timedelta(days=days_back)).strftime("%Y-%m-%d")

        url = "https://newsapi.org/v2/everything"
        params: dict[str, str | int] = {
            "q": query,
            "from": from_date,
            "sortBy": "relevancy",
            "language": "en",
            "pageSize": min(max_articles, 100),
            "apiKey": self._api_key,  # type: ignore[assignment]
        }

        response = await self._client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        if data.get("status") != "ok":
            logger.warning(f"NewsAPI search error: {data.get('message', 'unknown')}")
            return []

        return self._articles_to_signals(
            articles=data.get("articles", []),
            default_category="business",
            source_type="api",
        )

    # ------------------------------------------------------------------
    # Article → Signal mapping
    # ------------------------------------------------------------------

    def _articles_to_signals(
        self,
        articles: list[dict[str, Any]],
        default_category: str,
        source_type: str,
    ) -> list[IngestedSignal]:
        """Map raw NewsAPI articles to ``IngestedSignal`` objects."""
        signals: list[IngestedSignal] = []

        for article in articles[:25]:  # cap per batch
            title = (article.get("title") or "").strip()
            description = (article.get("description") or "").strip()
            url = (article.get("url") or "").strip()
            published = article.get("publishedAt")

            if not title:
                continue

            # Try to extract a city mention from title/description
            city = self._extract_city(f"{title} {description}")

            # Estimate impact based on category and keywords
            impact = self._estimate_news_impact(title, description, default_category)

            signals.append(
                IngestedSignal(
                    source_name="news_monitor",
                    source_type=source_type,
                    category=default_category,
                    title=title[:250],
                    description=description[:500] if description else None,
                    url=url,
                    city=city,
                    expected_impact_pct=impact,
                    confidence=0.55,
                    signal_strength=5,
                    event_start_date=self._parse_date(published),
                    raw_data={"source": article.get("source", {}).get("name")},
                )
            )

        return signals

    @staticmethod
    def _extract_city(text: str) -> str | None:
        """Simple keyword-based city extraction from article text."""
        city_map = {
            "Bengaluru": "Bengaluru", "Bangalore": "Bengaluru",
            "Mumbai": "Mumbai", "Bombay": "Mumbai",
            "Delhi": "Delhi", "New Delhi": "Delhi",
            "Hyderabad": "Hyderabad", "Chennai": "Chennai",
            "Kolkata": "Kolkata", "Calcutta": "Kolkata",
            "Pune": "Pune", "Ahmedabad": "Ahmedabad",
            "Jaipur": "Jaipur", "Lucknow": "Lucknow",
            "Chandigarh": "Chandigarh", "Goa": "Goa",
            "Gurugram": "Gurugram", "Noida": "Noida",
        }
        lower = text.lower()
        for alias, canonical in city_map.items():
            if alias.lower() in lower:
                return canonical
        return None

    @staticmethod
    def _estimate_news_impact(title: str, description: str, category: str) -> float:
        """Estimate occupancy impact % based on news content keywords."""
        combined = (f"{title} {description}").lower()

        # High-impact keywords
        if any(kw in combined for kw in ("summit", "g20", "international conference",
                                           "world expo", "global forum")):
            return 20.0
        if any(kw in combined for kw in ("airport launch", "new airport", "highway opening",
                                           "expressway", "metro inauguration")):
            return 15.0
        if any(kw in combined for kw in ("expo", "trade fair", "industry summit",
                                           "mice", "convention")):
            return 12.0
        if any(kw in combined for kw in ("delegation", "diplomatic", "bilateral",
                                           "state visit")):
            return 18.0
        if any(kw in combined for kw in ("conference", "seminar", "forum",
                                           "leadership")):
            return 8.0

        return 5.0  # default low impact

    @staticmethod
    def _parse_date(date_str: str | None) -> datetime | None:
        """Parse an ISO 8601 date string, returning None on failure."""
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            return None

    # ------------------------------------------------------------------
    # Template fallback
    # ------------------------------------------------------------------

    def _template_signals(self) -> list[IngestedSignal]:
        """Return template signals when the API is unavailable."""
        signals: list[IngestedSignal] = []

        for city in self.MICE_CITIES:
            signals.append(
                IngestedSignal(
                    source_name="news_monitor",
                    source_type="api",
                    category="corporate",
                    title=f"MICE Event Season — {city}",
                    description=(
                        f"Corporate conferences, exhibitions, and business events in {city}. "
                        f"Major IT corridor demand driver."
                    ),
                    city=city,
                    expected_impact_pct=12.0,
                    confidence=0.65,
                    signal_strength=5,
                )
            )

        signals.append(
            IngestedSignal(
                source_name="news_monitor",
                source_type="api",
                category="infrastructure",
                title="New Flight Route / Airport Expansion",
                description="New flight routes or airport expansions increase connectivity and tourism demand.",
                expected_impact_pct=8.0,
                confidence=0.50,
                signal_strength=4,
            )
        )

        signals.append(
            IngestedSignal(
                source_name="news_monitor",
                source_type="api",
                category="geopolitical",
                title="Diplomatic Summit / International Delegation",
                description="High-level diplomatic visits or international summits driving hotel demand in host cities.",
                expected_impact_pct=20.0,
                confidence=0.60,
                signal_strength=6,
            )
        )

        logger.info(f"News ingestion (template): {len(signals)} signals generated")
        return signals
