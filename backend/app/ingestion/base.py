"""Base ingestion class for all signal sources."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx
from loguru import logger


@dataclass
class IngestedSignal:
    """Normalised signal data produced by an ingestion module."""
    source_name: str
    source_type: str
    category: str
    title: str
    description: str | None = None
    url: str | None = None
    city: str | None = None
    state: str | None = None
    country: str = "India"
    event_start_date: datetime | None = None
    event_end_date: datetime | None = None
    expected_impact_pct: float | None = None
    confidence: float | None = None
    signal_strength: int | None = None
    raw_data: dict | None = None

    def to_dict(self) -> dict:
        return {
            "source_name": self.source_name,
            "source_type": self.source_type,
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "url": self.url,
            "city": self.city,
            "state": self.state,
            "country": self.country,
            "event_start_date": self.event_start_date.isoformat() if self.event_start_date else None,
            "event_end_date": self.event_end_date.isoformat() if self.event_end_date else None,
            "expected_impact_pct": self.expected_impact_pct,
            "confidence": self.confidence,
            "signal_strength": self.signal_strength,
            "raw_data": self.raw_data,
        }


class BaseIngestionModule(ABC):
    """Abstract base for signal ingestion modules."""

    def __init__(self, name: str, category: str):
        self.name = name
        self.category = category
        self._client = httpx.AsyncClient(timeout=30.0)

    @abstractmethod
    async def poll(self) -> list[IngestedSignal]:
        """Poll the data source and return new signals."""
        pass

    async def close(self):
        await self._client.aclose()

    def estimate_impact(
        self,
        event_scale: str = "local",
        expected_visitors: int | None = None,
        historical_lift: float | None = None,
    ) -> float:
        """Estimate occupancy impact % for an event."""
        if historical_lift:
            return historical_lift

        scale_map = {
            "hyper_local": 3.0,
            "local": 5.0,
            "regional": 10.0,
            "national": 15.0,
            "international": 25.0,
        }
        return scale_map.get(event_scale, 5.0)
