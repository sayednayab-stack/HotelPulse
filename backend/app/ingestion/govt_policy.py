"""Government policy monitoring — GST changes, tourism schemes, e-visa expansions, policy announcements.

Sources:
1. **PIB (Press Information Bureau) RSS** — official Indian government press releases
2. **Google News RSS** — hospitality policy, GST, tourism scheme news
3. **Template** as guaranteed fallback
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal


# PIB RSS feed URLs
PIB_RSS_FEEDS: list[dict[str, str]] = [
    {"url": "https://pib.gov.in/Rss/rss.aspx?cat=3&language=en", "label": "PIB Tourism"},
    {"url": "https://pib.gov.in/Rss/rss.aspx?cat=1&language=en", "label": "PIB Economy"},
    {"url": "https://pib.gov.in/Rss/rss.aspx?cat=4&language=en", "label": "PIB Finance"},
]

# Policy keywords to watch
POLICY_KEYWORDS: list[str] = [
    "GST", "tourism", "hotel", "hospitality", "e-visa", "visa on arrival",
    "travel", "infrastructure", "highway", "airport", "railway",
    "promotion", "scheme", "incentive", "subsidy", "tax",
]

# Category impact mapping
POLICY_IMPACTS: dict[str, dict[str, float]] = {
    "gst_reduction": {"impact": 10.0, "confidence": 0.70, "strength": 7},
    "gst_increase": {"impact": -10.0, "confidence": 0.70, "strength": 7},
    "evisa_expansion": {"impact": 15.0, "confidence": 0.75, "strength": 8},
    "tourism_scheme": {"impact": 12.0, "confidence": 0.65, "strength": 6},
    "infrastructure": {"impact": 18.0, "confidence": 0.60, "strength": 7},
    "policy_uncertainty": {"impact": -5.0, "confidence": 0.40, "strength": 3},
}


class GovtPolicyIngestion(BaseIngestionModule):
    """Ingests government policy signals that affect hotel demand.

    Tracks official PIB releases and news for policy changes related to
    hospitality, tourism, taxation, and infrastructure development.
    """

    def __init__(self) -> None:
        super().__init__(name="govt_policy", category="government")

    async def poll(self) -> list[IngestedSignal]:
        signals: list[IngestedSignal] = []

        # 1. PIB RSS feeds (official government source)
        try:
            pib_signals = await self._fetch_pib_rss()
            signals.extend(pib_signals)
            logger.info(f"PIB policy: {len(pib_signals)} signals")
        except Exception as exc:
            logger.warning(f"PIB RSS failed: {exc}")

        # 2. Google News RSS for hospitality policy news
        try:
            news_signals = await self._fetch_policy_news()
            signals.extend(news_signals)
            logger.info(f"Policy news: {len(news_signals)} signals")
        except Exception as exc:
            logger.warning(f"Policy news RSS failed: {exc}")

        # 3. Template fallback
        if not signals:
            logger.info("No live policy sources — using template signals")
            return self._template_signals()

        return signals

    # ------------------------------------------------------------------
    # PIB RSS
    # ------------------------------------------------------------------

    async def _fetch_pib_rss(self) -> list[IngestedSignal]:
        """Fetch PIB press releases and filter for hospitality-relevant items."""
        signals: list[IngestedSignal] = []

        for feed in PIB_RSS_FEEDS:
            try:
                response = await self._client.get(
                    feed["url"], headers={"User-Agent": "HotelPulse/1.0"},
                    follow_redirects=True, timeout=15.0,
                )
                response.raise_for_status()

                import xml.etree.ElementTree as ET
                root = ET.fromstring(response.text)
                entries = root.findall(".//item")

                for entry in entries[:10]:
                    title = (entry.findtext("title") or "").strip()
                    if not title:
                        continue

                    desc = (entry.findtext("description") or "")
                    if not self._is_relevant(title + " " + desc):
                        continue

                    pub_date = self._parse_rss_date(entry.findtext("pubDate"))
                    policy_type = self._classify_policy(title + " " + desc)
                    impact = POLICY_IMPACTS.get(policy_type, {})

                    signals.append(IngestedSignal(
                        source_name="govt_policy", source_type="api", category="government",
                        title=title[:300],
                        description=desc[:400] or None,
                        url=entry.findtext("link"),
                        city=None,  # National policy — affects all cities
                        event_start_date=pub_date or datetime.utcnow(),
                        event_end_date=(pub_date or datetime.utcnow()) + timedelta(days=180),
                        expected_impact_pct=impact.get("impact", 8.0),
                        confidence=impact.get("confidence", 0.50),
                        signal_strength=int(impact.get("strength", 5)),
                    ))

            except Exception as exc:
                logger.debug(f"PIB feed {feed['label']} failed: {exc}")
                continue

        return signals

    # ------------------------------------------------------------------
    # Google News RSS
    # ------------------------------------------------------------------

    async def _fetch_policy_news(self) -> list[IngestedSignal]:
        """Search Google News RSS for hospitality policy changes."""
        query = "India GST hotel OR tourism scheme OR e-visa OR hospitality policy 2026"
        url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True,
        )
        response.raise_for_status()

        import xml.etree.ElementTree as ET
        root = ET.fromstring(response.text)
        entries = root.findall(".//item")

        signals: list[IngestedSignal] = []
        for entry in entries[:12]:
            title = (entry.findtext("title") or "").strip()
            if not title:
                continue

            if not self._is_relevant(title):
                continue

            pub_date = self._parse_rss_date(entry.findtext("pubDate"))
            policy_type = self._classify_policy(title)
            impact = POLICY_IMPACTS.get(policy_type, {})

            signals.append(IngestedSignal(
                source_name="govt_policy", source_type="rss", category="government",
                title=title[:300],
                description=(entry.findtext("description") or "")[:400] or None,
                url=entry.findtext("link"),
                city=None,
                event_start_date=pub_date or datetime.utcnow(),
                event_end_date=(pub_date or datetime.utcnow()) + timedelta(days=180),
                expected_impact_pct=impact.get("impact", 8.0),
                confidence=impact.get("confidence", 0.50),
                signal_strength=int(impact.get("strength", 5)),
            ))

        return signals

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _is_relevant(text: str) -> bool:
        text_lower = text.lower()
        return any(kw.lower() in text_lower for kw in POLICY_KEYWORDS)

    @staticmethod
    def _classify_policy(text: str) -> str:
        text_lower = text.lower()
        if "gst" in text_lower and ("reduc" in text_lower or "cut" in text_lower or "lower" in text_lower):
            return "gst_reduction"
        if "gst" in text_lower and ("increase" in text_lower or "hike" in text_lower or "raise" in text_lower):
            return "gst_increase"
        if "e-visa" in text_lower or "evisa" in text_lower or "visa on arrival" in text_lower:
            return "evisa_expansion"
        if "tourism" in text_lower and ("scheme" in text_lower or "promotion" in text_lower or "campaign" in text_lower):
            return "tourism_scheme"
        if "airport" in text_lower or "highway" in text_lower or "infrastructure" in text_lower:
            return "infrastructure"
        return "policy_uncertainty"

    @staticmethod
    def _parse_rss_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(date_str).replace(tzinfo=None)
        except Exception:
            return None

    def _template_signals(self) -> list[IngestedSignal]:
        return [
            IngestedSignal(
                source_name="govt_policy", source_type="template", category="government",
                title="GST rate review for hospitality sector",
                description="Government considering GST rate rationalisation for the hospitality sector. Potential reduction from 18% to 12% for hotel rooms under ₹7,500.",
                city=None,
                event_start_date=datetime.utcnow(),
                event_end_date=datetime.utcnow() + timedelta(days=180),
                expected_impact_pct=10.0,
                confidence=0.55,
                signal_strength=6,
            ),
            IngestedSignal(
                source_name="govt_policy", source_type="template", category="government",
                title="E-visa expansion to new countries",
                description="India expanding e-visa facility to citizens of 10+ new countries. Expected to boost inbound international tourism.",
                city=None,
                event_start_date=datetime.utcnow(),
                event_end_date=datetime.utcnow() + timedelta(days=365),
                expected_impact_pct=15.0,
                confidence=0.60,
                signal_strength=7,
            ),
        ]
