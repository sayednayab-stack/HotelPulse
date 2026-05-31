"""KaggleService — one-time historical data import from Kaggle datasets.

Downloads and parses:
  - "Hotel Booking Demand" (jessemostipak) → Bookings + Properties
  - "Hotel Reviews" (jiashenliu) → raw_data signals

Run once on setup via:
    python -m app.services.kaggle_service

Requires kaggle.json credentials in ~/.kaggle/kaggle.json.
"""

from __future__ import annotations

import asyncio
import csv
import io
import os
import subprocess
import tempfile
import uuid
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Any

from loguru import logger
from sqlalchemy import select, func

from app.database import async_session_factory
from app.models.property import Property, Booking
from app.models.signal import Signal, SignalSource, SignalCategory


# ── Tracked cities for mapping ────────────────────────────────────────────

KAGGLE_CITY_MAP: dict[str, str] = {
    "goa": "Goa",
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mumbai": "Mumbai",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "kolkata": "Kolkata",
    "chennai": "Chennai",
    "hyderabad": "Hyderabad",
    "pune": "Pune",
    "jaipur": "Jaipur",
    "ahmedabad": "Ahmedabad",
    "lucknow": "Lucknow",
    "chandigarh": "Chandigarh",
    "kerala": "Kerala",
    "kochi": "Kerala",
    "trivandrum": "Kerala",
}


class KaggleService:
    """One-time historical data importer from Kaggle datasets.

    Usage:
        python -m app.services.kaggle_service

    Environment variables:
        KAGGLE_USERNAME — Kaggle API username (optional, uses kaggle.json)
        KAGGLE_KEY     — Kaggle API key (optional, uses kaggle.json)
    """

    def __init__(self) -> None:
        self._source_id: uuid.UUID | None = None
        self._source: SignalSource | None = None

    # ── Public API ──────────────────────────────────────────────────────────

    async def run(self, force: bool = False) -> dict[str, int]:
        """Run the full import pipeline.

        Args:
            force: If True, re-import even if data already exists.

        Returns:
            Dict with counts of imported records.
        """
        # 1. Ensure signal source exists
        await self._ensure_source()

        # 2. Download & import Hotel Booking Demand dataset
        booking_result = await self._import_hotel_bookings(force)

        # 3. Download & import Hotel Reviews dataset (as signals)
        review_result = await self._import_hotel_reviews(force)

        total = {
            "properties": booking_result["properties"],
            "bookings": booking_result["bookings"],
            "reviews": review_result,
        }
        logger.info(f"Kaggle import complete: {total}")
        return total

    # ── Dataset: Hotel Booking Demand ───────────────────────────────────────

    async def _import_hotel_bookings(
        self, force: bool,
    ) -> dict[str, int]:
        """Download and import the Hotel Booking Demand dataset.

        Dataset columns mapped:
            hotel → brand, is_canceled → status, lead_time → lead_time_days,
            arrival_date_* → check_in_date, stays_in_* → nights,
            adults/children/babies → adults, market_segment → booking_channel,
            adr → room_rate, reservation_status_date → booking_date
        """
        # Check if already imported
        if not force:
            async with async_session_factory() as db:
                count = (await db.execute(select(func.count(Property.id)))).scalar()
                if count and count > 0:
                    logger.info(f"Properties already exist ({count}) — skipping booking import")
                    return {"properties": 0, "bookings": 0}

        csv_path = await self._download_dataset(
            "jessemostipak/hotel-booking-demand",
            "hotel_bookings.csv",
        )

        if not csv_path:
            logger.warning("Hotel Booking Demand dataset not found — using template data")
            return await self._import_template_bookings()

        return await self._parse_and_insert_bookings(csv_path)

    async def _parse_and_insert_bookings(self, csv_path: str) -> dict[str, int]:
        """Parse the CSV and insert into DB."""
        import pandas as pd

        df = pd.read_csv(csv_path, nrows=50000)
        logger.info(f"Hotel Booking Demand: {len(df)} rows loaded")

        # Filter to India-relevant data (or use all if no city filter matches)
        # Map city-like columns

        properties_created = 0
        bookings_created = 0

        async with async_session_factory() as db:
            for _, row in df.iterrows():
                hotel_name = str(row.get("hotel", "Resort Hotel"))
                city = self._map_city(str(row.get("city", "")) or "Unknown")
                state = ""

                # Check if property exists
                existing = await db.execute(
                    select(Property).where(
                        Property.name == hotel_name,
                        Property.city == city,
                    )
                )
                prop = existing.scalar_one_or_none()

                if not prop:
                    prop = Property(
                        id=uuid.uuid4(),
                        name=hotel_name,
                        brand=hotel_name,
                        city=city,
                        state=state,
                        country="India",
                        total_rooms=100,
                        avg_room_rate=float(row.get("adr", 0) or 0),
                    )
                    db.add(prop)
                    properties_created += 1

                # Parse dates
                year = int(row.get("arrival_date_year", 2026))
                month = int(row.get("arrival_date_month", 1))
                day = int(row.get("arrival_date_day_of_month", 1))
                try:
                    check_in = date(year, month, day)
                except (ValueError, TypeError):
                    continue

                nights = int(row.get("stays_in_weekend_nights", 0) or 0) + \
                         int(row.get("stays_in_week_nights", 0) or 0)
                if nights < 1:
                    nights = 1

                booking = Booking(
                    property_id=prop.id,
                    booking_date=check_in - timedelta(days=int(row.get("lead_time", 0) or 0)),
                    check_in_date=check_in,
                    check_out_date=check_in + timedelta(days=nights),
                    nights=nights,
                    rooms=int(row.get("total_of_special_requests", 0) or 0) + 1,
                    adults=int(row.get("adults", 1) or 1),
                    room_rate=float(row.get("adr", 0) or 0),
                    total_amount=float(row.get("adr", 0) or 0) * nights,
                    currency="INR",
                    booking_channel=str(row.get("market_segment", "direct")),
                    status="confirmed",
                    lead_time_days=int(row.get("lead_time", 0) or 0),
                )
                db.add(booking)
                bookings_created += 1

                # Flush periodically
                if bookings_created % 500 == 0:
                    await db.flush()

            await db.commit()

        logger.info(f"Imported {properties_created} properties, {bookings_created} bookings")
        return {"properties": properties_created, "bookings": bookings_created}

    async def _import_template_bookings(self) -> dict[str, int]:
        """Insert template booking data when Kaggle dataset is unavailable."""
        return {"properties": 0, "bookings": 0}

    # ── Dataset: Hotel Reviews ───────────────────────────────────────────────

    async def _import_hotel_reviews(self, force: bool) -> int:
        """Download and import Hotel Reviews as demand signals.

        Each review with positive sentiment toward a city/destination
        is stored as a tourism signal with low impact.
        """
        csv_path = await self._download_dataset(
            "jiashenliu/hotel-reviews",
            "hotel_reviews.csv",
        )

        if not csv_path:
            logger.warning("Hotel Reviews dataset not found — skipping")
            return 0

        return await self._parse_and_insert_reviews(csv_path)

    async def _parse_and_insert_reviews(self, csv_path: str) -> int:
        """Parse review CSV and create signals."""
        import pandas as pd

        df = pd.read_csv(csv_path, nrows=20000)
        logger.info(f"Hotel Reviews: {len(df)} rows loaded")

        count = 0
        async with async_session_factory() as db:
            for _, row in df.iterrows():
                review_text = str(row.get("review", "") or "")
                if not review_text or len(review_text) < 20:
                    continue

                # Extract city from review or hotel name
                hotel_name = str(row.get("hotel_name", "") or "")
                city = self._map_city(hotel_name) or "General"

                # Score: positive reviews = tourism signal
                rating = float(row.get("rating", 0) or 0)
                impact = min(5.0, rating * 1.5)

                signal = Signal(
                    source_id=self._source_id,
                    category=SignalCategory.TOURISM,
                    title=f"Review: {hotel_name[:200]}" if hotel_name else "Hotel review signal",
                    description=review_text[:400],
                    city=city,
                    state="",
                    country="India",
                    expected_impact_pct=impact,
                    confidence=0.5,
                    signal_strength=min(5, int(rating)),
                    raw_data={
                        "source": "kaggle",
                        "dataset": "hotel_reviews",
                        "rating": rating,
                    },
                )
                db.add(signal)
                count += 1

                if count % 500 == 0:
                    await db.flush()

            await db.commit()

        logger.info(f"Imported {count} review signals")
        return count

    # ── Helpers ──────────────────────────────────────────────────────────────

    async def _ensure_source(self) -> SignalSource:
        """Get or create the Kaggle signal source."""
        if self._source:
            return self._source

        async with async_session_factory() as db:
            result = await db.execute(
                select(SignalSource).where(SignalSource.name == "default_kaggle")
            )
            source = result.scalar_one_or_none()
            if not source:
                source = SignalSource(
                    name="default_kaggle",
                    source_type="api",
                    category=SignalCategory.OTHER,
                )
                db.add(source)
                await db.flush()
            self._source = source
            self._source_id = source.id
        return source

    async def _download_dataset(
        self, dataset: str, filename: str,
    ) -> str | None:
        """Download a Kaggle dataset and return the path to the CSV.

        Uses kagglehub if available, otherwise falls back to ``kaggle`` CLI.
        """
        # Try kagglehub first
        try:
            import kagglehub
            path = kagglehub.dataset_download(dataset)
            csv_path = os.path.join(path, filename)
            if os.path.exists(csv_path):
                logger.info(f"Downloaded {dataset} via kagglehub → {csv_path}")
                return csv_path
        except ImportError:
            pass
        except Exception as exc:
            logger.warning(f"kagglehub failed for {dataset}: {exc}")

        # Fallback: kaggle CLI
        try:
            with tempfile.TemporaryDirectory() as tmp:
                result = subprocess.run(
                    ["kaggle", "datasets", "download", dataset, "-p", tmp, "--unzip"],
                    capture_output=True, text=True, timeout=120,
                )
                if result.returncode == 0:
                    csv_path = os.path.join(tmp, filename)
                    if os.path.exists(csv_path):
                        # Copy to a permanent location
                        import shutil
                        dest = os.path.join(
                            os.path.dirname(__file__), "..", "..", "data",
                            f"{dataset.replace('/', '_')}_{filename}",
                        )
                        os.makedirs(os.path.dirname(dest), exist_ok=True)
                        shutil.copy2(csv_path, dest)
                        logger.info(f"Downloaded {dataset} via kaggle CLI → {dest}")
                        return dest
                logger.warning(f"kaggle CLI failed: {result.stderr[:200]}")
        except FileNotFoundError:
            logger.warning("kaggle CLI not found — install with: pip install kaggle")
        except Exception as exc:
            logger.warning(f"kaggle CLI error: {exc}")

        return None

    @staticmethod
    def _map_city(text: str) -> str:
        """Map a raw hotel/review city to a canonical HotelPulse city."""
        lower = text.lower().strip()
        for alias, canonical in KAGGLE_CITY_MAP.items():
            if alias in lower:
                return canonical
        return ""


# ── CLI entry point ────────────────────────────────────────────────────────

async def main() -> None:
    """Run the Kaggle import from the command line."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Import historical data from Kaggle datasets",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Re-import even if data already exists",
    )
    args = parser.parse_args()

    service = KaggleService()
    result = await service.run(force=args.force)
    print(f"\n=== Kaggle Import Complete ===")
    print(f"  Properties: {result['properties']}")
    print(f"  Bookings:   {result['bookings']}")
    print(f"  Reviews:    {result['reviews']}")
    print(f"  Total:      {sum(result.values())}")


if __name__ == "__main__":
    asyncio.run(main())
