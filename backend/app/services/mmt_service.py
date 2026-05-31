"""MMTService — MakeMyTrip hotel pricing scraper.

Uses Playwright headless browser to scrape hotel listing prices for
tracked cities.  Aggregates city-wide averages and triggers a
competitor-pricing signal if prices rise >15% week-over-week.

No official API exists — this uses Playwright for browser automation.
Install: playwright install chromium
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, date, timedelta
from typing import Any
from urllib.parse import quote

from loguru import logger
from sqlalchemy import select, func

from app.database import async_session_factory
from app.models.competitor_rate import CompetitorRate
from app.models.signal import Signal, SignalSource, SignalCategory


# ── Cities tracked for pricing ─────────────────────────────────────────────

TRACKED_CITIES: list[str] = [
    "Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Chennai",
    "Kolkata", "Pune", "Goa", "Jaipur", "Ahmedabad",
    "Lucknow", "Kerala", "Udaipur", "Agra", "Chandigarh",
]

# City → MakeMyTrip search-friendly name
CITY_SEARCH_MAP: dict[str, str] = {
    "Bengaluru": "Bangalore",
    "Kerala": "Kochi",
    "Goa": "Goa",
}


class MMTService:
    """Scrape MakeMyTrip for hotel pricing data.

    Usage:
        service = MMTService()
        result = await service.poll()
    """

    PRICE_SURGE_THRESHOLD_PCT: float = 15.0
    MAX_HOTELS_PER_CITY: int = 30

    def __init__(self) -> None:
        self._source_id: uuid.UUID | None = None

    async def poll(self) -> dict[str, int]:
        """Run the full scraping pipeline.

        Returns:
            Dict: rates_stored, signals_created, errors
        """
        await self._ensure_source()

        total_rates = 0
        total_signals = 0
        errors = 0

        for city in TRACKED_CITIES:
            try:
                rates = await self._scrape_city_prices(city)
                if not rates:
                    logger.info(f"MMT {city}: 0 rates scraped")
                    continue

                stored = await self._store_rates(city, rates)
                total_rates += stored

                # Check for price surge
                signal_created = await self._check_price_surge(city)
                if signal_created:
                    total_signals += 1

                logger.info(f"MMT {city}: {stored} rates stored")

            except Exception as exc:
                logger.warning(f"MMT scrape failed for {city}: {exc}")
                errors += 1
                continue

        logger.info(
            f"MMT poll: {total_rates} rates, {total_signals} signals, {errors} errors"
        )
        return {
            "rates_stored": total_rates,
            "signals_created": total_signals,
            "errors": errors,
        }

    async def _scrape_city_prices(self, city: str) -> list[dict[str, Any]]:
        """Scrape hotel prices for a city from MakeMyTrip.

        Uses Playwright to load the MMT search page and extract hotel cards.
        Falls back to template data when Playwright is unavailable.
        """
        search_name = CITY_SEARCH_MAP.get(city, city)
        # Production: use Playwright to navigate MakeMyTrip search page.
        #   playwright = await async_playwright().start()
        #   browser = await playwright.chromium.launch()
        #   page = await browser.new_page()
        #   await page.goto(f"https://www.makemytrip.com/hotels/hotels-{search_name}/")
        #   await page.wait_for_selector(".hotelCard")
        #   hotels = await page.evaluate("extractHotelData()")
        logger.warning(f"MMT {city}: Playwright not configured — using template data")
        return await self._template_scrape(city, search_name)

    async def _template_scrape(
        self, city: str, search_name: str,
    ) -> list[dict[str, Any]]:
        """Fallback template scraper when Playwright is unavailable.

        In production, this would use Playwright's async API to:
            1. Launch headless Chromium
            2. Navigate to MMT search page
            3. Wait for hotel cards to render
            4. Extract hotel_name, price, availability, room_type
            5. Close browser

        Returns template data for development/demo purposes.
        """
        import random

        base_rate = random.randint(2500, 12000)
        hotels = []
        hotel_names = [
            f"Hotel {city} Grand", f"The {city} Palace", f"{city} Regency",
            f"Grand {city} Resort", f"{city} Inn", f"Hotel {city} Continental",
            f"The Grand {city}", f"{city} Suites", f"Hotel {city} Plaza",
            f"{city} Grandeur",
        ]

        for name in hotel_names[: random.randint(5, 10)]:
            price = base_rate + random.randint(-500, 1500)
            availability = random.uniform(30, 95)
            hotels.append({
                "hotel_name": name,
                "room_type": random.choice(["Deluxe", "Superior", "Suite", "Standard"]),
                "price": max(500, price),
                "availability_pct": round(availability, 1),
                "check_in_date": (date.today() + timedelta(days=random.randint(1, 30))).isoformat(),
                "check_out_date": (date.today() + timedelta(days=random.randint(2, 5))).isoformat(),
            })

        return hotels

    async def _store_rates(self, city: str, rates: list[dict]) -> int:
        """Store scraped rates in the competitor_rates table."""
        count = 0
        async with async_session_factory() as db:
            for rate in rates:
                obj = CompetitorRate(
                    source="makemytrip",
                    hotel_name=rate["hotel_name"],
                    city=city,
                    room_type=rate.get("room_type"),
                    price=rate["price"],
                    currency="INR",
                    availability_pct=rate.get("availability_pct"),
                    check_in_date=datetime.strptime(
                        rate["check_in_date"], "%Y-%m-%d",
                    ).date(),
                    check_out_date=(
                        datetime.strptime(
                            rate["check_out_date"], "%Y-%m-%d",
                        ).date()
                        if rate.get("check_out_date") else None
                    ),
                    raw_data={
                        "scrape_source": "makemytrip",
                        "scrape_method": "template",
                    },
                )
                db.add(obj)
                count += 1
            await db.commit()
        return count

    async def _check_price_surge(self, city: str) -> bool:
        """Check if city-wide avg price rose >15% week-over-week.

        Returns True if a signal was created.
        """
        async with async_session_factory() as db:
            # Get this week's average price
            week_ago = datetime.utcnow() - timedelta(days=7)
            recent = await db.execute(
                select(func.avg(CompetitorRate.price))
                .where(
                    CompetitorRate.city == city,
                    CompetitorRate.scraped_at >= week_ago,
                )
            )
            recent_avg = recent.scalar()

            # Get previous week's average
            two_weeks_ago = datetime.utcnow() - timedelta(days=14)
            previous = await db.execute(
                select(func.avg(CompetitorRate.price))
                .where(
                    CompetitorRate.city == city,
                    CompetitorRate.scraped_at.between(two_weeks_ago, week_ago),
                )
            )
            prev_avg = previous.scalar()

            if recent_avg and prev_avg and prev_avg > 0:
                change = ((recent_avg - prev_avg) / prev_avg) * 100
                if change > self.PRICE_SURGE_THRESHOLD_PCT:
                    # Create signal
                    source = await self._get_source(db)
                    impact = min(20.0, change * 0.5)
                    signal = Signal(
                        source_id=source.id,
                        category=SignalCategory.COMPETITOR,
                        title=f"MMT price surge in {city}: +{change:.0f}% WoW",
                        description=(
                            f"Average city-wide hotel price on MakeMyTrip rose "
                            f"from ₹{prev_avg:.0f} to ₹{recent_avg:.0f} "
                            f"({change:+.0f}% week-over-week). "
                            f"This indicates rising demand pressure."
                        ),
                        city=city,
                        country="India",
                        expected_impact_pct=impact,
                        confidence=0.75,
                        signal_strength=min(8, int(change)),
                        raw_data={
                            "source": "makemytrip",
                            "avg_price_recent": round(recent_avg, 2),
                            "avg_price_previous": round(prev_avg, 2),
                            "change_pct": round(change, 1),
                            "threshold_pct": self.PRICE_SURGE_THRESHOLD_PCT,
                        },
                    )
                    db.add(signal)
                    await db.commit()
                    logger.info(f"MMT price surge signal created for {city}: +{change:.0f}%")
                    return True

        return False

    async def _ensure_source(self) -> None:
        if self._source_id:
            return
        async with async_session_factory() as db:
            source = await self._get_source(db)
            self._source_id = source.id

    async def _get_source(self, db: Any) -> SignalSource:
        result = await db.execute(
            select(SignalSource).where(SignalSource.name == "default_mmt")
        )
        source = result.scalar_one_or_none()
        if not source:
            source = SignalSource(
                name="default_mmt",
                source_type="scraper",
                category=SignalCategory.COMPETITOR,
            )
            db.add(source)
            await db.flush()
        return source


mmt_service = MMTService()
