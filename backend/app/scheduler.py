"""Background scheduler for automatic signal ingestion.

Uses APScheduler's AsyncIOScheduler to poll all signal sources at a
configurable interval. Runs inside the FastAPI lifespan.

Each poll job follows the same pattern as the ``POST /api/v1/signals/poll/{source}``
endpoint — deduplication, fingerprinting, and WebSocket broadcast — but is
triggered automatically rather than by a user click.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import async_session_factory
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
from app.models.signal import Signal, SignalCategory, SignalSource
from app.models.alert import Alert
from app.schemas.signal import SignalRead
from app.schemas.alert import AlertRead
from app.services.alert_service import alert_service
from app.ws_manager import ws_manager


# ── Ingestion registry (same map as signals.py) ──────────────────────────

_SOURCE_REGISTRY: dict[str, type] = {
    "sports": SportsIngestion,
    "festivals": FestivalIngestion,
    "news": NewsIngestion,
    "weather": WeatherIngestion,
    "social": SocialIngestion,
    "marriages": MarriageSeasonIngestion,
    "academic": AcademicIngestion,
    "govt_holidays": GovtHolidayIngestion,
    "pilgrimage": PilgrimageIngestion,
    "flight_routes": FlightRoutesIngestion,
    "films": FilmsIngestion,    "ota_promotions":OTAPromotionIngestion,
    "hotel_closures": HotelClosureIngestion,
    "disasters": DisasterIngestion,
    "conventions": ConventionIngestion,
    "viral_trends": ViralTrendsIngestion,    "govt_policy":   GovtPolicyIngestion,
    "trends":        TrendsIngestion,
    "mmt_pricing":   MMTPricingIngestion,
    "uber_surge":    UberIngestion,
}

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


# ── Helpers (mirror signals.py internals) ─────────────────────────────────

def _to_naive_utc(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _make_fingerprint(title: str, city: str | None, event_start: datetime | None) -> str:
    return f"{title[:300]}|{city or ''}|{_to_naive_utc(event_start) or ''}"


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


# ── Polling job ───────────────────────────────────────────────────────────

async def _poll_source(source_type: str) -> None:
    """Poll a single signal source and persist new signals.

    This is the background equivalent of ``POST /signals/poll/{source}``.
    It is designed to be resilient — failures log a warning and are caught
    so that one failing source never crashes the scheduler.
    """
    cls = _SOURCE_REGISTRY.get(source_type)
    if not cls:
        logger.warning(f"Scheduler: unknown source_type={source_type}")
        return

    ingestor = cls()
    try:
        new_signals = await ingestor.poll()
    except Exception as exc:
        logger.warning(f"Scheduler poll/{source_type} — fetch failed: {exc}")
        return
    finally:
        await ingestor.close()

    if not new_signals:
        logger.info(f"Scheduler poll/{source_type} — 0 new signals fetched")
        return

    # Persist to DB inside a single session
    async with async_session_factory() as db:
        try:
            db_source = await _get_or_create_source(db, source_type)
            existing = await _get_existing_fingerprints(db, db_source.id)

            ingested: list[Signal] = []
            skipped = 0
            cap = settings.MAX_SIGNALS_PER_POLL

            for sig in new_signals:
                if len(ingested) >= cap:
                    skipped += len(new_signals) - len(ingested) - skipped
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
                ingested.append(s)

            db_source.last_polled_at = datetime.utcnow()
            await db.commit()

            # Broadcast newly ingested signals to all connected WebSocket clients
            if ingested and ws_manager.active_connections > 0:
                broadcast_data = [
                    SignalRead.model_validate(sig).model_dump(mode="json")
                    for sig in ingested
                ]
                await ws_manager.broadcast("signals:new", broadcast_data)

            logger.info(
                f"Scheduler poll/{source_type}: "
                f"ingested={len(ingested)} skipped={skipped} "
                f"fetched={len(new_signals)}"
            )

        except Exception as exc:
            await db.rollback()
            logger.error(f"Scheduler poll/{source_type} — DB persist failed: {exc}")
            return

    # Run alert generation after successful signal persistence
    await _generate_alerts_after_poll(source_type)


# ── Alert generation after poll ───────────────────────────────────────────

async def _generate_alerts_after_poll(source_type: str) -> None:
    """Evaluate recently-polled signals and generate alerts.

    Called after every successful ``_poll_source()``. Opens a fresh DB
    session, runs the alert service, and broadcasts any new alerts to
    connected WebSocket clients.

    This is intentionally resilient — failures are logged but never crash
    the scheduler.
    """
    async with async_session_factory() as db:
        try:
            result = await alert_service.generate_alerts(db)
            await db.commit()

            generated = result["generated"]
            by_severity = result["by_severity"]

            if generated > 0:
                # Broadcast the new alerts to WebSocket clients
                if ws_manager.active_connections > 0:
                    new_alerts_result = await db.execute(
                        select(Alert)
                        .where(Alert.is_acknowledged == False)
                        .order_by(Alert.generated_at.desc())
                        .limit(generated)
                    )
                    new_alerts = new_alerts_result.scalars().all()
                    if new_alerts:
                        broadcast_data = [
                            AlertRead.model_validate(a).model_dump(mode="json")
                            for a in new_alerts
                        ]
                        await ws_manager.broadcast("alerts:new", broadcast_data)

                logger.info(
                    f"Scheduler alerts/{source_type}: generated {generated} new "
                    f"alerts {by_severity} — {result['total_active']} active"
                )

        except Exception as exc:
            await db.rollback()
            logger.warning(
                f"Scheduler alerts/{source_type} — generation failed: {exc}"
            )


# ── Scheduler lifecycle ───────────────────────────────────────────────────

_scheduler: AsyncIOScheduler | None = None


def start_scheduler() -> None:
    """Create and start the background signal-polling scheduler.

    Call this during FastAPI lifespan startup.
    """
    global _scheduler

    if _scheduler is not None:
        logger.warning("Scheduler already running — skipping start")
        return

    interval_minutes = settings.AUTO_POLL_INTERVAL_MINUTES
    source_types = list(_SOURCE_REGISTRY.keys())

    _scheduler = AsyncIOScheduler()

    for idx, source_type in enumerate(source_types):
        # Stagger initial run so sources don't hammer APIs simultaneously
        first_run = datetime.now(timezone.utc).replace(microsecond=0) \
            + timedelta(seconds=5 * idx)

        _scheduler.add_job(
            _poll_source,
            trigger=IntervalTrigger(minutes=interval_minutes),
            args=[source_type],
            id=f"poll_{source_type}",
            name=f"Poll {source_type} signals",
            next_run_time=first_run,
            replace_existing=True,
            misfire_grace_time=300,
        )

    _scheduler.start()
    logger.info(
        f"Background scheduler started — polling {len(source_types)} sources "
        f"every {interval_minutes} min"
    )


def stop_scheduler() -> None:
    """Shut down the background scheduler gracefully.

    Call this during FastAPI lifespan shutdown.
    """
    global _scheduler

    if _scheduler is None:
        return

    _scheduler.shutdown(wait=False)
    _scheduler = None
    logger.info("Background scheduler stopped")
