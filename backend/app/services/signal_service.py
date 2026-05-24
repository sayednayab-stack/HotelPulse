"""Service layer — signal ingestion and management."""

from datetime import datetime, date
from typing import Any

from loguru import logger


class SignalService:
    """Business logic for signal ingestion and management."""

    async def ingest_signal(
        self,
        source_id: str,
        category: str,
        title: str,
        description: str | None = None,
        url: str | None = None,
        city: str | None = None,
        state: str | None = None,
        country: str = "India",
        event_start_date: datetime | None = None,
        event_end_date: datetime | None = None,
        expected_impact_pct: float | None = None,
        confidence: float | None = None,
        signal_strength: int | None = None,
        raw_data: dict | None = None,
    ) -> dict[str, Any]:
        """Ingest a new demand signal into the system."""
        signal = {
            "source_id": source_id,
            "category": category,
            "title": title,
            "description": description,
            "url": url,
            "city": city,
            "state": state,
            "country": country,
            "event_start_date": event_start_date,
            "event_end_date": event_end_date,
            "expected_impact_pct": expected_impact_pct,
            "confidence": confidence,
            "signal_strength": signal_strength,
            "raw_data": raw_data,
            "detected_at": datetime.utcnow(),
        }
        logger.info(f"Ingested signal: {title[:60]}")
        return signal

    async def get_active_signals(
        self,
        city: str | None = None,
        category: str | None = None,
        days_ahead: int = 30,
    ) -> list[dict]:
        """Retrieve active signals for a given context."""
        # Placeholder — will query DB when integrated
        return []

    async def get_signals_by_city(self, city: str) -> list[dict]:
        """Get all signals for a specific city."""
        return await self.get_active_signals(city=city)

    async def get_signal_summary(self, city: str) -> dict[str, Any]:
        """Get a summary of signals for a city dashboard."""
        signals = await self.get_active_signals(city=city)
        categories: dict[str, int] = {}
        for s in signals:
            cat = s.get("category", "unknown")
            categories[cat] = categories.get(cat, 0) + 1
        return {
            "city": city,
            "total_signals": len(signals),
            "by_category": categories,
        }


signal_service = SignalService()
