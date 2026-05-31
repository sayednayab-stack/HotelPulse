"""Signal management API endpoints."""

import asyncio
import uuid
from datetime import datetime, timedelta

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
from app.ingestion.marriages import MarriageSeasonIngestion
from app.ingestion.academic import AcademicIngestion
from app.ingestion.govt_holidays import GovtHolidayIngestion
from app.ingestion.pilgrimage import PilgrimageIngestion
from app.ingestion.flight_routes import FlightRoutesIngestion
from app.ingestion.films import FilmsIngestion
from app.ingestion.ota_promotions import OTAPromotionIngestion
from app.ingestion.hotel_closures import HotelClosureIngestion
from app.ingestion.disasters import DisasterIngestion
from app.ingestion.conventions import ConventionIngestion
from app.ingestion.viral_trends import ViralTrendsIngestion
from app.ingestion.govt_policy import GovtPolicyIngestion
from app.ingestion.trends import TrendsIngestion
from app.ingestion.mmt import MMTPricingIngestion
from app.ingestion.uber import UberIngestion
from app.ingestion.base import fetch_og_image, get_fallback_image
from app.database import get_db
from app.ws_manager import ws_manager

router = APIRouter(prefix="/signals", tags=["signals"])

_POLL_SOURCE_DEFAULTS: dict[str, tuple[str, SignalCategory]] = {
    "sports":        ("default_sports",        SignalCategory.SPORTS),
    "festivals":     ("default_festivals",     SignalCategory.FESTIVAL),
    "news":          ("default_news",          SignalCategory.BUSINESS),
    "weather":       ("default_weather",       SignalCategory.WEATHER),
    "social":        ("default_social",        SignalCategory.SOCIAL_MEDIA),
    "marriages":     ("default_marriages",     SignalCategory.FESTIVAL),
    "academic":      ("default_academic",      SignalCategory.ACADEMIC),
    "govt_holidays": ("default_govt_holidays", SignalCategory.GOVERNMENT),
    "pilgrimage":    ("default_pilgrimage",    SignalCategory.PILGRIMAGE),
    "flight_routes": ("default_flight_routes", SignalCategory.CORPORATE),
    "films":         ("default_films",         SignalCategory.MEDIA),
    "ota_promotions":("default_ota_promotions", SignalCategory.CORPORATE),
    "hotel_closures":("default_hotel_closures", SignalCategory.COMPETITOR),
    "disasters":     ("default_disasters",     SignalCategory.DISASTER),
    "conventions":   ("default_conventions",   SignalCategory.CORPORATE),
    "viral_trends":  ("default_viral_trends",  SignalCategory.MEDIA),
    "govt_policy":   ("default_govt_policy",   SignalCategory.GOVERNMENT),
    "trends":        ("default_trends",        SignalCategory.SOCIAL_MEDIA),
    "mmt_pricing":   ("default_mmt",           SignalCategory.COMPETITOR),
    "uber_surge":    ("default_uber",          SignalCategory.TOURISM),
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
    q = q.order_by(Signal.created_at.desc(), Signal.id.desc()).limit(200)
    result = await db.execute(q)
    signals = result.scalars().all()

    # Ensure every signal has an image_url — fall back to category-based Unsplash photo
    out: list[SignalRead] = []
    for sig in signals:
        rd = sig.raw_data
        if isinstance(rd, dict):
            curr_img = rd.get("image_url")
            if not curr_img:
                rd = dict(rd, image_url=get_fallback_image(
                        sig.category.value, sig.title or "", sig.description or "", sig.city or "",
                    ))
        out.append(SignalRead.model_validate(dict(
            id=sig.id,
            source_id=sig.source_id,
            category=sig.category,
            title=sig.title,
            description=sig.description,
            url=sig.url,
            city=sig.city,
            state=sig.state,
            country=sig.country,
            event_start_date=sig.event_start_date,
            event_end_date=sig.event_end_date,
            detected_at=sig.detected_at,
            expected_impact_pct=sig.expected_impact_pct,
            confidence=sig.confidence,
            signal_strength=sig.signal_strength,
            raw_data=rd,
            created_at=sig.created_at,
            source_logo_url=rd.get("source_logo_url") if isinstance(rd, dict) else None,
            source_url=rd.get("source_url") if isinstance(rd, dict) else None,
            source_name_display=rd.get("source_name_display") if isinstance(rd, dict) else None,
            image_url=rd.get("image_url") if isinstance(rd, dict) else None,
        )))
    return out


@router.post("", response_model=SignalRead, status_code=201)
async def ingest_signal(data: SignalCreate, db: AsyncSession = Depends(get_db)):
    """Manually ingest a demand signal."""
    signal = Signal(**data.model_dump())
    db.add(signal)
    await db.flush()
    await db.refresh(signal)

    # Broadcast to WebSocket clients
    if ws_manager.active_connections > 0:
        broadcast_data = SignalRead.model_validate(signal).model_dump(mode="json")
        await ws_manager.broadcast("signals:new", [broadcast_data])

    return signal


@router.post("/poll/{source_type}")
async def poll_source(source_type: str, db: AsyncSession = Depends(get_db)):
    """Trigger a manual poll of a signal source and persist results to the database."""
    ingestion_map = {
        "sports":        SportsIngestion,
        "festivals":     FestivalIngestion,
        "news":          NewsIngestion,
        "weather":       WeatherIngestion,
        "social":        SocialIngestion,
        "marriages":     MarriageSeasonIngestion,
        "academic":      AcademicIngestion,
        "govt_holidays": GovtHolidayIngestion,
        "pilgrimage":    PilgrimageIngestion,
        "flight_routes": FlightRoutesIngestion,
        "films":         FilmsIngestion,
        "ota_promotions":OTAPromotionIngestion,
        "hotel_closures":HotelClosureIngestion,
        "disasters":     DisasterIngestion,
        "conventions":   ConventionIngestion,
        "viral_trends":  ViralTrendsIngestion,
        "govt_policy":   GovtPolicyIngestion,
        "trends":        TrendsIngestion,
        "mmt_pricing":   MMTPricingIngestion,
        "uber_surge":    UberIngestion,
    }

    cls = ingestion_map.get(source_type)
    if not cls:
        raise HTTPException(status_code=400, detail=f"Unknown source type: {source_type}")

    ingestor = cls()
    try:
        new_signals = await ingestor.poll()
        db_source = await _get_or_create_source(db, source_type)

        existing = await _get_existing_fingerprints(db, db_source.id)

        ingested_signals: list[Signal] = []
        ingested = 0
        skipped = 0
        cap = settings.MAX_SIGNALS_PER_POLL

        _batch_base = datetime.utcnow()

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

            # Stagger timestamps by 1ms per signal so within-batch ordering
            # is deterministic (Windows clock resolution is ~15ms, causing
            # identical timestamps for all signals in fast loops).
            batch_ts = _batch_base + timedelta(milliseconds=ingested)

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
                detected_at=batch_ts,
                created_at=batch_ts,
            )
            db.add(s)
            existing.add(fp)
            ingested_signals.append(s)
            ingested += 1

        db_source.last_polled_at = datetime.utcnow()
        await db.flush()

        # Broadcast newly ingested signals to all connected WebSocket clients.
        # No refresh needed: all Signal fields are populated at Python-level before flush.
        if ingested_signals and ws_manager.active_connections > 0:
            broadcast_data = [
                SignalRead.model_validate(sig).model_dump(mode="json")
                for sig in ingested_signals
            ]
            await ws_manager.broadcast("signals:new", broadcast_data)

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


@router.post("/backfill-images")
async def backfill_images(
    force: bool = Query(False, description="Re-generate even for signals that already have an Unsplash fallback image"),
    db: AsyncSession = Depends(get_db),
):
    """Backfill ``image_url`` for all existing signals that have a ``url``
    but no ``image_url`` in their ``raw_data``.

    Fetches each article/page URL and extracts the ``og:image`` meta tag.
    Updates the ``raw_data`` JSON in-place with the discovered image URL.

    Pass ``?force=true`` to regenerate images for signals that already have
    an Unsplash fallback — useful after expanding the image pools.
    """
    result = await db.execute(
        select(Signal).where(Signal.raw_data.isnot(None))
    )
    all_signals = result.scalars().all()

    total = len(all_signals)
    updated = 0
    skipped_no_url = 0
    skipped_has_image = 0
    failed = 0

    # Collect signals that need backfilling
    to_backfill: list[Signal] = []
    no_url_fallback: list[Signal] = []
    for sig in all_signals:
        rd = sig.raw_data
        if not isinstance(rd, dict):
            continue

        curr_img = rd.get("image_url")

        # If force=True and current image is an Unsplash fallback, clear it
        # so it can be regenerated with a more diverse image from the new pools.
        if curr_img and force and curr_img.startswith("https://images.unsplash.com"):
            rd = dict(rd)
            rd.pop("image_url", None)
            sig.raw_data = rd
            curr_img = None  # treat as "no image" going forward

        if curr_img:
            skipped_has_image += 1
            continue

        article_url = rd.get("url") or sig.url
        if not article_url or "://" not in article_url:
            no_url_fallback.append(sig)
        else:
            to_backfill.append(sig)

    # Assign fallback Unsplash images for signals without URLs
    for sig in no_url_fallback:
        sig.raw_data = dict(sig.raw_data, image_url=get_fallback_image(
                sig.category.value, sig.title or "", sig.description or "", sig.city or "",
            ))
        updated += 1

    logger.info(
        f"Backfill: {total} total, {len(to_backfill)} need og:image fetch, "
        f"{len(no_url_fallback)} assigned fallback images"
    )

    # Fetch og:image concurrently with a semaphore
    sem = asyncio.Semaphore(10)

    async def _backfill_one(sig: Signal) -> bool:
        article_url = sig.raw_data.get("url") or sig.url or ""
        async with sem:
            try:
                og_img = await fetch_og_image(article_url, timeout=5.0)
                if og_img:
                    # Reassign entire dict to trigger SQLAlchemy JSON change tracking
                    sig.raw_data = dict(sig.raw_data, image_url=og_img)  # type: ignore[arg-type]
                    return True
            except Exception:
                pass
        return False

    # Process in batches of 20 to avoid overwhelming the DB session
    batch_size = 20
    for i in range(0, len(to_backfill), batch_size):
        batch = to_backfill[i:i + batch_size]
        tasks = [asyncio.ensure_future(_backfill_one(sig)) for sig in batch]
        results = await asyncio.gather(*tasks)
        updated += sum(1 for r in results if r)
        failed += sum(1 for r in results if not r)
        await db.flush()

    await db.commit()

    logger.info(
        f"Backfill complete: {updated} updated, {failed} failed, "
        f"{skipped_has_image} already had image, {skipped_no_url} no URL"
    )

    return {
        "total_signals_checked": total,
        "updated_with_image_url": updated,
        "failed_to_fetch": failed,
        "already_had_image_url": skipped_has_image,
        "no_url_available": skipped_no_url,
    }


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
