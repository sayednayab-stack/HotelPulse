"""Signal management API endpoints."""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.schemas.signal import SignalCreate, SignalRead, SignalSourceCreate, SignalSourceRead
from app.services.signal_service import signal_service
from app.ingestion.sports import SportsIngestion
from app.ingestion.festivals import FestivalIngestion
from app.ingestion.news import NewsIngestion
from app.ingestion.weather import WeatherIngestion
from app.ingestion.social import SocialIngestion

router = APIRouter(prefix="/signals", tags=["signals"])

# In-memory store for demo
_signals: dict[str, dict] = {}
_sources: dict[str, dict] = {}


@router.get("/sources", response_model=list[SignalSourceRead])
async def list_sources():
    """List all configured signal sources."""
    return list(_sources.values())


@router.post("/sources", response_model=SignalSourceRead, status_code=201)
async def create_source(data: SignalSourceCreate):
    """Register a new signal data source."""
    source = data.model_dump()
    source["id"] = str(uuid.uuid4())
    source["is_active"] = True
    source["last_polled_at"] = None
    source["created_at"] = datetime.utcnow()
    _sources[source["id"]] = source
    return source


@router.get("", response_model=list[SignalRead])
async def list_signals(
    city: str | None = None,
    category: str | None = None,
    source_id: str | None = None,
    days_back: int = Query(7, ge=1, le=90),
):
    """List demand signals with optional filters."""
    items = list(_signals.values())

    if city:
        items = [s for s in items if s.get("city", "").lower() == city.lower()]
    if category:
        items = [s for s in items if s.get("category") == category]
    if source_id:
        items = [s for s in items if s.get("source_id") == source_id]

    return items


@router.post("", response_model=SignalRead, status_code=201)
async def ingest_signal(data: SignalCreate):
    """Manually ingest a demand signal."""
    signal = data.model_dump()
    signal["id"] = str(uuid.uuid4())
    signal["detected_at"] = datetime.utcnow()
    signal["created_at"] = datetime.utcnow()
    _signals[signal["id"]] = signal
    return signal


@router.post("/poll/{source_type}")
async def poll_source(source_type: str):
    """Trigger a manual poll of a signal source."""
    ingestion_map = {
        "sports": SportsIngestion(),
        "festivals": FestivalIngestion(),
        "news": NewsIngestion(),
        "weather": WeatherIngestion(),
        "social": SocialIngestion(),
    }

    ingestor = ingestion_map.get(source_type)
    if not ingestor:
        raise HTTPException(status_code=400, detail=f"Unknown source type: {source_type}")

    try:
        new_signals = await ingestor.poll()
        results = []
        for sig in new_signals:
            sig_dict = sig.to_dict()
            sig_dict["id"] = str(uuid.uuid4())
            sig_dict["source_id"] = str(uuid.uuid4())
            sig_dict["detected_at"] = datetime.utcnow()
            sig_dict["created_at"] = datetime.utcnow()
            _signals[sig_dict["id"]] = sig_dict
            results.append(sig_dict)

        return {"source": source_type, "signals_ingested": len(results), "signals": results}
    finally:
        await ingestor.close()


@router.get("/summary")
async def signal_summary(city: str | None = None):
    """Get an aggregate summary of active signals."""
    items = list(_signals.values())
    if city:
        items = [s for s in items if s.get("city", "").lower() == city.lower()]

    categories: dict[str, int] = {}
    cities: dict[str, int] = {}
    for s in items:
        cat = s.get("category", "unknown")
        categories[cat] = categories.get(cat, 0) + 1
        c = s.get("city", "unknown")
        cities[c] = cities.get(c, 0) + 1

    return {
        "total_signals": len(items),
        "by_category": categories,
        "by_city": cities,
        "top_categories": sorted(categories.items(), key=lambda x: -x[1])[:5],
    }
