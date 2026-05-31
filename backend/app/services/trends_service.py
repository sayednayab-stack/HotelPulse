"""TrendsService — Google Trends search volume tracking.

Uses the unofficial pytrends library (no API key required) to fetch weekly
search volume for hotel-demand-related keywords across tracked cities.

Stores results in the ``trends`` table and flags rising keywords (score > 70)
by creating Signal records.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, date, timedelta
from typing import Any

import pandas as pd
from loguru import logger
from sqlalchemy import select

from app.database import async_session_factory
from app.models.trend import Trend
from app.models.signal import Signal, SignalSource, SignalCategory


# ── Keywords tracked per city ──────────────────────────────────────────────

TRACKED_KEYWORDS: list[str] = [
    # Core hotel demand
    "{city} hotels",
    "{city} hotel deals",
    "{city} resorts",
    "{city} places to stay",
    # Event-driven
    "{city} events",
    "{city} things to do",
    "{city} nightlife",
    "{city} tourism",
]

TRACKED_CITIES: list[str] = [
    "Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Chennai",
    "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Goa",
    "Lucknow", "Chandigarh", "Kerala", "Agra", "Udaipur",
]


class TrendsService:
    """Fetch and store Google Trends data for hotel demand signals.

    Usage:
        service = TrendsService()
        result = await service.poll()
    """

    RISING_THRESHOLD: int = 70

    def __init__(self) -> None:
        self._source_id: uuid.UUID | None = None

    async def poll(self) -> dict[str, int]:
        """Fetch trend scores for all tracked keywords/cities.

        Returns:
            Dict with counts: trends_stored, signals_created
        """
        try:
            from pytrends.request import TrendReq
            # pytrends init is synchronous — run in thread to avoid blocking event loop
            pytrends = await asyncio.to_thread(
                lambda: TrendReq(hl="en-IN", tz=330),
            )
        except ImportError:
            logger.error("pytrends not installed — run: pip install pytrends")
            return {"trends_stored": 0, "signals_created": 0}
        except Exception as exc:
            logger.warning(f"pytrends init failed: {exc}")
            return {"trends_stored": 0, "signals_created": 0}

        await self._ensure_source()

        total_stored = 0
        total_signals = 0
        week_start = self._current_week_start()

        for city in TRACKED_CITIES:
            for keyword_template in TRACKED_KEYWORDS:
                keyword = keyword_template.format(city=city)
                try:
                    # pytrends is synchronous — run in thread to avoid blocking event loop
                    score = await asyncio.to_thread(
                        self._fetch_keyword, pytrends, keyword,
                    )
                    if score is None:
                        continue

                    is_rising = score >= self.RISING_THRESHOLD

                    # Store trend record
                    async with async_session_factory() as db:
                        trend = Trend(
                            keyword=keyword,
                            city=city,
                            score=score,
                            week_start=week_start,
                            is_rising=is_rising,
                            raw_data={"fetched_at": datetime.utcnow().isoformat()},
                        )
                        db.add(trend)
                        await db.commit()
                        total_stored += 1

                    # Create signal if rising
                    if is_rising:
                        sig_source = await self._create_rising_signal(
                            keyword, city, score,
                        )
                        if sig_source:
                            total_signals += 1

                    logger.debug(f"Trend {keyword}: score={score} rising={is_rising}")

                except Exception as exc:
                    logger.warning(f"Trend fetch failed for {keyword}: {exc}")
                    continue

        logger.info(
            f"Trends poll: {total_stored} trends stored, "
            f"{total_signals} rising signals"
        )
        return {"trends_stored": total_stored, "signals_created": total_signals}

    def _fetch_keyword(
        self, pytrends: Any, keyword: str,
    ) -> int | None:
        """Fetch interest over time for a single keyword.  SYNCHRONOUS.

        Must be called via ``await asyncio.to_thread()`` from async context.
        Returns a 0–100 score, or None on failure.
        """
        try:
            pytrends.build_payload(
                kw_list=[keyword],
                timeframe="today 3-m",
                geo="IN",
                cat=0,  # All categories
            )
            data = pytrends.interest_over_time()
            if data.empty or keyword not in data.columns:
                return None
            # Use the most recent week's score
            return int(data[keyword].iloc[-1])
        except Exception:
            return None

    async def _create_rising_signal(
        self, keyword: str, city: str, score: int,
    ) -> bool:
        """Create a Signal record when a keyword is trending above threshold."""
        impact = min(15.0, (score - self.RISING_THRESHOLD) * 0.5)
        confidence = min(0.9, score / 100.0)

        async with async_session_factory() as db:
            source = await self._get_source(db)
            signal = Signal(
                source_id=source.id,
                category=SignalCategory.SOCIAL_MEDIA,
                title=f"Trending search: {keyword}",
                description=(
                    f"Google search volume for \"{keyword}\" reached {score}/100 "
                    f"— indicating rising traveller interest in {city}."
                ),
                city=city,
                country="India",
                expected_impact_pct=impact,
                confidence=confidence,
                signal_strength=min(8, int(score / 12.5)),
                raw_data={
                    "source": "google_trends",
                    "keyword": keyword,
                    "score": score,
                    "threshold": self.RISING_THRESHOLD,
                },
            )
            db.add(signal)
            await db.commit()
            return True

    async def _ensure_source(self) -> None:
        """Ensure the Google Trends signal source exists."""
        if self._source_id:
            return
        async with async_session_factory() as db:
            source = await self._get_source(db)
            self._source_id = source.id

    async def _get_source(self, db: Any) -> SignalSource:
        result = await db.execute(
            select(SignalSource).where(SignalSource.name == "default_trends")
        )
        source = result.scalar_one_or_none()
        if not source:
            source = SignalSource(
                name="default_trends",
                source_type="api",
                category=SignalCategory.SOCIAL_MEDIA,
            )
            db.add(source)
            await db.flush()
        return source

    @staticmethod
    def _current_week_start() -> date:
        """Return the Monday of the current week."""
        today = date.today()
        return today - timedelta(days=today.weekday())


# ── Convenience function for scheduler ─────────────────────────────────────

trends_service = TrendsService()
