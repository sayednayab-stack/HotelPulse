"""Signal management API endpoints."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.config import settings
from app.schemas.signal import SignalCreate, SignalRead, SignalSourceCreate, SignalSourceRead
from app.models.signal import Signal, SignalSource, SignalCategory
from app.ingestion.sports import SportsIngestion
from app.ingestion.festivals import FestivalIngestion
from app.ingestion.news import NewsIngestion
from app.ingestion.weather import WeatherIngestion
from app.ingestion.social import SocialIngestion
from app.database import get_db

router = APIRouter(prefix="/signals", tags=["signals"])

_POLL_SOURCE_DEFAULTS: dict[str, tuple[str, SignalCategory]] = {
    "sports":    ("default_sports",    SignalCategory.SPORTS),
    "festivals": ("default_festivals", SignalCategory.FESTIVAL),
    "news":      ("default_news",      SignalCategory.BUSINESS),
    "weather":   ("default_weather",   SignalCategory.WEATHER),
    "social":    ("default_social",    SignalCategory.SOCIAL_MEDIA),
}


def _to_naive_utc(dt: datetime | None) -> datetime | None:
    """Strip timezone from a datetime, converting to UTC first if needed."""
    if dt is not None and dt.tzinfo is not None:
        from datetime import timezone
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _make_fingerprint(title: str, city: str | None, event_start_date: datetime | None) -> str:
    return f"{title[:300]}|{city or ''}|{_to_naive_utc(event_start_date) or ''}"


async def _get_existing_fingerprints(db: AsyncSession, source_id: uuid.UUID) -> set[str]:
    result = await db.execute(
        select(Signal.title, Signal.city, Signal.event_start_date)
        .where(Signal.source_id == source_id)
    )
    return {
        _make_fingerprint(r.title, r.city, r.event_start_date)
        for r in result.all()
    }


async def _get_or_create_source(db: AsyncSession, source_type: str) -> SignalSource:
    name, category = _POLL_SOURCE_DEFAULTS[source_type]
    result = await db.execute(select(SignalSource).where(SignalSource.name == name))
    source = result.scalar_one_or_none()
    if not source:
        source = SignalSource(name=name, source_type="api", category=category)
        db.add(source)
        await db.flush()
    return source


@router.get("/sources", response_model=list[SignalSourceRead])
async def list_sources(db: AsyncSession = Depends(get_db)):
    """List all configured signal sources."""
    result = await db.execute(select(SignalSource))
    return result.scalars().all()


@router.post("/sources", response_model=SignalSourceRead, status_code=201)
async def create_source(data: SignalSourceCreate, db: AsyncSession = Depends(get_db)):
    """Register a new signal data source."""
    source = SignalSource(**data.model_dump())
    source.is_active = True
    db.add(source)
    await db.flush()
    await db.refresh(source)
    return source


@router.get("", response_model=list[SignalRead])
async def list_signals(
    city: str | None = None,
    category: str | None = None,
    source_id: str | None = None,
    days_back: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
):
    """List demand signals with optional filters."""
    q = select(Signal)
    if city:
        q = q.where(func.lower(Signal.city) == city.lower())
    if category:
        try:
            q = q.where(Signal.category == SignalCategory(category))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid category: {category}")
    if source_id:
        try:
            q = q.where(Signal.source_id == uuid.UUID(source_id))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid source_id format")
    q = q.order_by(Signal.detected_at.desc()).limit(200)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("", response_model=SignalRead, status_code=201)
async def ingest_signal(data: SignalCreate, db: AsyncSession = Depends(get_db)):
    """Manually ingest a demand signal."""
    signal = Signal(**data.model_dump())
    db.add(signal)
    await db.flush()
    await db.refresh(signal)
    return signal


@router.post("/poll/{source_type}")
async def poll_source(source_type: str, db: AsyncSession = Depends(get_db)):
    """Trigger a manual poll of a signal source and persist results to the database."""
    ingestion_map = {
        "sports":    SportsIngestion,
        "festivals": FestivalIngestion,
        "news":      NewsIngestion,
        "weather":   WeatherIngestion,
        "social":    SocialIngestion,
    }

    cls = ingestion_map.get(source_type)
    if not cls:
        raise HTTPException(status_code=400, detail=f"Unknown source type: {source_type}")

    ingestor = cls()
    try:
        new_signals = await ingestor.poll()
        db_source = await _get_or_create_source(db, source_type)

        existing = await _get_existing_fingerprints(db, db_source.id)

        ingested = 0
        skipped = 0
        cap = settings.MAX_SIGNALS_PER_POLL

        for sig in new_signals:
            if ingested >= cap:
                skipped += len(new_signals) - ingested - skipped
                break

            fp = _make_fingerprint(
                sig.title or "",
                sig.city,
                sig.event_start_date,
            )
            if fp in existing:
                skipped += 1
                continue

            sig_dict = sig.to_dict()
            raw_category = sig_dict.get("category", "other")
            try:
                cat = SignalCategory(raw_category)
            except ValueError:
                cat = SignalCategory.OTHER

            s = Signal(
                source_id=db_source.id,
                category=cat,
                title=(sig.title or "")[:300],
                description=sig.description,
                url=sig.url,
                city=sig.city,
                state=sig.state,
                country=sig.country or "India",
                event_start_date=_to_naive_utc(sig.event_start_date),
                event_end_date=_to_naive_utc(sig.event_end_date),
                expected_impact_pct=sig.expected_impact_pct,
                confidence=sig.confidence,
                signal_strength=sig.signal_strength,
                raw_data=sig_dict,
            )
            db.add(s)
            existing.add(fp)
            ingested += 1

        db_source.last_polled_at = datetime.utcnow()
        await db.flush()

        logger.info(
            f"poll/{source_type}: ingested={ingested} skipped={skipped} "
            f"fetched={len(new_signals)}"
        )
        return {
            "source": source_type,
            "signals_ingested": ingested,
            "signals_skipped": skipped,
            "signals_fetched": len(new_signals),
        }
    finally:
        await ingestor.close()


@router.get("/summary")
async def signal_summary(city: str | None = None, db: AsyncSession = Depends(get_db)):
    """Get an aggregate summary of active signals using SQL GROUP BY."""
    city_filter = func.lower(Signal.city) == city.lower() if city else None

    cat_q = select(Signal.category, func.count(Signal.id).label("cnt")).group_by(Signal.category)
    city_q = select(Signal.city, func.count(Signal.id).label("cnt")).group_by(Signal.city)
    total_q = select(func.count(Signal.id))

    if city_filter is not None:
        cat_q = cat_q.where(city_filter)
        city_q = city_q.where(city_filter)
        total_q = total_q.where(city_filter)

    cat_rows = (await db.execute(cat_q)).all()
    city_rows = (await db.execute(city_q)).all()
    total = (await db.execute(total_q)).scalar_one()

    categories = {row.category.value: row.cnt for row in cat_rows}
    cities = {(row.city or "unknown"): row.cnt for row in city_rows}

    return {
        "total_signals": total,
        "by_category": categories,
        "by_city": cities,
        "top_categories": sorted(categories.items(), key=lambda x: -x[1])[:5],
    }


@router.post("/{signal_id}/action-plan")
async def generate_signal_action_plan(
    signal_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Generate an AI-powered action plan for a demand signal."""
    try:
        sig_uuid = uuid.UUID(signal_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid signal ID")

    result = await db.execute(select(Signal).where(Signal.id == sig_uuid))
    signal = result.scalar_one_or_none()
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")

    plan = await _build_action_plan(signal)
    return {"signal_id": signal_id, "plan": plan}


async def _build_action_plan(signal: Signal) -> str:
    if settings.LLM_API_KEY:
        try:
            from litellm import acompletion

            prompt = f"""You are HotelPulse, an AI assistant for hotel demand managers in India.
A demand signal has been detected. Generate a concise, actionable hotel operations plan.

Signal: {signal.title}
Category: {signal.category.value}
City: {signal.city or "Unknown"}
Expected occupancy impact: {signal.expected_impact_pct or "Unknown"}%
Confidence: {int((signal.confidence or 0) * 100)}%
Event dates: {signal.event_start_date} to {signal.event_end_date or "N/A"}
Description: {signal.description or "N/A"}

Write a practical 5-7 point action plan for a hotel GM covering:
pricing adjustments, staffing, inventory management, and guest experience.
Be specific to the signal type and Indian hotel context. Use numbered points."""

            response = await acompletion(
                model=settings.LLM_MODEL,
                api_key=settings.LLM_API_KEY,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=450,
                temperature=0.3,
            )
            return response.choices[0].message.content.strip()
        except Exception as exc:
            logger.warning(f"LLM action plan failed: {exc}")

    return _template_action_plan(signal)


def _template_action_plan(signal: Signal) -> str:
    impact = signal.expected_impact_pct or 10
    city = signal.city or "your city"
    cat = signal.category.value
    price_adj = f"+{min(int(impact), 25)}%" if impact > 10 else "+10%"

    lines = [
        f"1. [Pricing] Increase room rates by {price_adj} for the event period. Apply yield management for premium room types.",
        f"2. [Staffing] Schedule 2–3 additional front desk and housekeeping staff during peak occupancy. Brief the team 48 hours before.",
        f"3. [Inventory] Review overbooking thresholds and release held rooms 72 hours before check-in.",
        f"4. [F&B] Pre-order 20–30% extra breakfast and banquet supplies. Coordinate vendors for {cat}-specific needs.",
        f"5. [Guest Experience] Prepare tailored welcome messages and local recommendations for the {cat} event.",
        f"6. [Revenue] Monitor competitor pricing in {city} daily. Adjust rates dynamically if demand spikes earlier than forecast.",
        f"7. [OTA] Ensure channel parity and update rate restrictions on OTA platforms at least 5 days before the event.",
    ]
    return "\n".join(lines)
