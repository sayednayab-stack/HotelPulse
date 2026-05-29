"""News ingestion module — monitors NewsAPI.org + Indian RSS feeds for demand-relevant events.

Covers business conferences, infrastructure announcements, geopolitical events,
and other news-driven demand triggers.

**Real API integration:** Uses NewsAPI_ (``/v2/top-headlines`` for breaking
business news in India, ``/v2/everything`` for keyword-based event discovery).

**RSS fallback:** When ``NEWSAPI_KEY`` is not set, or when NewsAPI returns no
results, falls back to live Indian news agency RSS feeds (TOI Business, NDTV,
The Hindu) — all free, unlimited, no key required.

Falls back to template signals when both API and RSS are unavailable.

.. _NewsAPI: https://newsapi.org/docs
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Any

import feedparser
from loguru import logger

from app.config import settings
from app.ingestion.base import (
    BaseIngestionModule,
    IngestedSignal,
    fetch_og_image,
    get_fallback_image,
)


# ── Indian news RSS feeds (free, unlimited, no API key) ─────────────────
# These are used as a fallback when NewsAPI quota is exhausted or unconfigured.

INDIAN_RSS_FEEDS: list[dict[str, Any]] = [
    {
        "url": "https://timesofindia.indiatimes.com/rssfeeds/1221656.cms",
        "label": "TOI Business",
        "topics": "business",
    },
    {
        "url": "https://feeds.feedburner.com/ndtvnews-top-stories",
        "label": "NDTV Top Stories",
        "topics": "general",
    },
    {
        "url": "https://www.thehindu.com/news/feeder/default.rss",
        "label": "The Hindu",
        "topics": "general",
    },
    {
        "url": "https://timesofindia.indiatimes.com/rssfeeds/66949542.cms",
        "label": "TOI India",
        "topics": "india",
    },
]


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

    # Keywords that indicate a relevant demand signal
    _RELEVANT_KW: set[str] = {
        "conference", "expo", "summit", "exhibition", "mice",
        "airport", "highway", "expressway", "metro", "railway", "inauguration",
        "delegation", "diplomatic", "bilateral", "g20", "state visit",
        "infrastructure", "development", "tourism", "hotel", "hospitality",
    }

    _OG_IMAGE_SEMAPHORE = asyncio.Semaphore(10)

    def __init__(self) -> None:
        super().__init__(name="news_monitor", category="business")
        self._api_key: str | None = settings.NEWSAPI_KEY

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def poll(self) -> list[IngestedSignal]:
        """Poll news sources and return event-related signals.

        Priority:
        1. NewsAPI (if ``NEWSAPI_KEY`` is set) — best quality
        2. Indian RSS feeds (free, unlimited) — fallback / supplement
        3. Template signals (guaranteed output)
        """
        signals: list[IngestedSignal] = []

        # 1. Try NewsAPI
        if self._api_key:
            try:
                signals = await self._poll_newsapi()
                if signals:
                    logger.info(f"NewsAPI: {len(signals)} real signals")
            except Exception as exc:
                logger.warning(f"NewsAPI request failed ({exc}) — trying RSS fallback")

        # 2. Supplement / fall back to Indian RSS feeds
        if not signals:
            try:
                rss_signals = await self._poll_rss_feeds()
                if rss_signals:
                    signals = rss_signals
                    logger.info(f"RSS feeds: {len(rss_signals)} signals")
            except Exception as exc:
                logger.warning(f"RSS feed fallback failed ({exc})")

        # 3. Template fallback (always returns something)
        if not signals:
            logger.info("No live news sources available — using template signals")
            return self._template_signals()

        return signals

    # ------------------------------------------------------------------
    # NewsAPI calls
    # ------------------------------------------------------------------

    async def _poll_newsapi(self) -> list[IngestedSignal]:
        """Poll all NewsAPI endpoints and return combined signals."""
        signals: list[IngestedSignal] = []

        # 1. Top headlines — India business news (fast, cheap query)
        business = await self._fetch_top_headlines(
            country="in", category="business", max_articles=20,
        )
        signals.extend(business)

        # 2. Event-specific searches — conferences & summits
        events = await self._search_news(
            query="India AND (conference OR expo OR summit OR exhibition)",
            days_back=30, max_articles=15,
        )
        for hit in events:
            hit.category = "corporate"
        signals.extend(events)

        # 3. Infrastructure news
        infra = await self._search_news(
            query="India AND (airport OR highway OR expressway OR metro OR railway)",
            days_back=14, max_articles=10,
        )
        for hit in infra:
            hit.category = "infrastructure"
        signals.extend(infra)

        # 4. Geopolitical / diplomatic
        geo = await self._search_news(
            query="India AND (summit OR delegation OR diplomatic OR bilateral OR G20)",
            days_back=14, max_articles=10,
        )
        for hit in geo:
            hit.category = "geopolitical"
        signals.extend(geo)

        return signals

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
    # Indian RSS feed fallback
    # ------------------------------------------------------------------

    async def _poll_rss_feeds(self) -> list[IngestedSignal]:
        """Fetch and parse Indian RSS news feeds for relevant signals."""
        all_signals: list[IngestedSignal] = []

        for feed_cfg in INDIAN_RSS_FEEDS:
            try:
                batch = await self._fetch_rss_feed(feed_cfg)
                all_signals.extend(batch)
            except Exception as exc:
                logger.debug(f"RSS {feed_cfg['label']} failed: {exc}")
                continue

        return all_signals

    async def _fetch_rss_feed(
        self, feed_cfg: dict[str, Any]
    ) -> list[IngestedSignal]:
        """Fetch a single RSS feed and extract relevant signals.

        For articles that don't have an embedded RSS image, fetches the
        article page to extract its ``og:image`` meta tag.
        """
        response = await self._client.get(
            feed_cfg["url"],
            headers={"User-Agent": "HotelPulse/1.0 (demand signal monitor)"},
            follow_redirects=True,
            timeout=15.0,
        )
        response.raise_for_status()

        feed = feedparser.parse(response.text)

        # ── First pass: collect metadata for each relevant entry ────────
        entries_meta: list[dict[str, Any]] = []
        article_urls_to_fetch: list[str] = []
        fetched_urls: set[str] = set()

        for entry in feed.entries[:15]:
            title = (entry.get("title") or "").strip()
            if not title:
                continue

            combined = f"{title} {entry.get('summary') or ''}"

            # Only keep articles relevant to hotel demand
            if not any(kw in combined.lower() for kw in self._RELEVANT_KW):
                continue

            url = entry.get("link") or ""

            # Extract cover image from RSS media_content or enclosures
            rss_image = _extract_rss_image(entry)

            meta: dict[str, Any] = {
                "title": title,
                "summary": entry.get("summary"),
                "url": url,
                "rss_image": rss_image,
                "city": self._extract_city(combined),
                "pub_date": self._parse_rss_date(entry.get("published")),
                "impact": self._estimate_news_impact(
                    title, entry.get("summary") or "", "business",
                ),
            }
            entries_meta.append(meta)

            # Schedule OG image fetch for articles without RSS images (deduped)
            if not rss_image and url and "://" in url and url not in fetched_urls:
                fetched_urls.add(url)
                article_urls_to_fetch.append(url)

        # ── Second pass: fetch OG images in parallel ────────────────────
        if article_urls_to_fetch:
            async def _fetch(url: str) -> str | None:
                async with self._OG_IMAGE_SEMAPHORE:
                    return await fetch_og_image(url, client=self._client, timeout=5.0)

            tasks = [asyncio.ensure_future(_fetch(url)) for url in article_urls_to_fetch]
            og_results = await asyncio.gather(*tasks)
            og_by_url = dict(zip(article_urls_to_fetch, og_results))
        else:
            og_by_url = {}

        # ── Third pass: build signals ───────────────────────────────────
        signals: list[IngestedSignal] = []
        feed_label = feed_cfg["label"]

        for meta in entries_meta:
            og_img = og_by_url.get(meta["url"])
            final_image = meta["rss_image"] or og_img

            signals.append(IngestedSignal(
                source_name="news_monitor",
                source_type="rss",
                category="business",
                title=meta["title"][:250],
                description=((meta["summary"] or "")[:400] or None),
                url=meta["url"],
                city=meta["city"],
                expected_impact_pct=meta["impact"],
                confidence=0.50,
                signal_strength=4,
                event_start_date=meta["pub_date"],
                source_name_display=feed_label,
                source_url=meta["url"],
                source_logo_url=_feed_logo(feed_cfg["url"]),
                image_url=final_image,
                raw_data={"source": feed_label},
            ))

        return signals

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

            source_meta = article.get("source", {}) or {}
            source_name = source_meta.get("name") or default_category

            # Extract article cover image from urlToImage field
            cover_image = (article.get("urlToImage") or "").strip() or None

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
                    source_name_display=source_name,
                    source_url=url,
                    source_logo_url=None,
                    image_url=cover_image,
                    raw_data={"source": source_name},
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

    # ------------------------------------------------------------------
    # Template fallback
    # ------------------------------------------------------------------

    def _template_signals(self) -> list[IngestedSignal]:
        """Return template signals when all live sources are unavailable."""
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
                    source_name_display="NewsAPI",
                    source_url="https://newsapi.org",
                    source_logo_url="https://newsapi.org/favicon.ico",
                    image_url=get_fallback_image("corporate", f"MICE Event Season — {city}", f"Corporate conferences, exhibitions, and business events in {city}.", city),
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
                source_name_display="NewsAPI",
                source_url="https://newsapi.org",
                source_logo_url="https://newsapi.org/favicon.ico",
                image_url=get_fallback_image("infrastructure", "New Flight Route / Airport Expansion", "New flight routes or airport expansions increase connectivity and tourism demand."),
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
                source_name_display="NewsAPI",
                source_url="https://newsapi.org",
                source_logo_url="https://newsapi.org/favicon.ico",
                image_url=get_fallback_image("geopolitical", "Diplomatic Summit / International Delegation", "High-level diplomatic visits or international summits driving hotel demand in host cities."),
            )
        )

        logger.info(f"News ingestion (template): {len(signals)} signals generated")
        return signals


# ── Helper: determine a feed's favicon URL ──────────────────────────────

def _feed_logo(feed_url: str) -> str | None:
    """Return a favicon URL for a known RSS feed URL, or ``None``."""
    domain_map: dict[str, str] = {
        "timesofindia":  "https://timesofindia.indiatimes.com/favicon.ico",
        "ndtv":          "https://www.ndtv.com/favicon.ico",
        "thehindu":      "https://www.thehindu.com/favicon.ico",
    }
    for key, url in domain_map.items():
        if key in feed_url.lower():
            return url
    return None


def _extract_rss_image(entry: dict) -> str | None:
    """Extract a cover image URL from an RSS feed entry.

    Checks (in order):
    1. ``media_content`` — modern RSS media namespace
    2. ``enclosures`` — older RSS enclosure element with image type
    3. ``media_thumbnail`` — thumbnail element in media namespace

    Returns the first valid image URL found, or ``None``.
    """
    # 1. media_content (most common: ESPN, NDTV, modern feeds)
    mc = entry.get("media_content")
    if mc and isinstance(mc, list):
        for m in mc:
            url = (m.get("url") or "").strip()
            if url and ("://" in url):
                return url

    # 2. enclosures (older feeds: TOI, etc.)
    encl = entry.get("enclosures")
    if encl and isinstance(encl, list):
        for e in encl:
            etype = (e.get("type") or "").lower()
            if "image" in etype:
                href = (e.get("href") or "").strip()
                if href and ("://" in href):
                    return href

    # 3. media_thumbnail (fallback)
    mt = entry.get("media_thumbnail")
    if mt and isinstance(mt, list):
        for m in mt:
            url = (m.get("url") or "").strip()
            if url and ("://" in url):
                return url

    return None
