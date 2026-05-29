"""Seed script — populates the database with sample hotel properties across India.

Usage:
    python seed.py

Requires the database tables to already exist (run ``python init_db.py`` first).
"""

import asyncio
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from app.models.property import Property
from app.models.signal import SignalCategory, SignalSource
from app.config import settings


# ── Sample Hotel Properties ─────────────────────────────────────────────

PROPERTIES = [
    # Mumbai — Luxury
    {
        "name": "Taj Mahal Palace",
        "brand": "Taj",
        "chain_group": "Indian Hotels Company",
        "city": "Mumbai",
        "state": "Maharashtra",
        "country": "India",
        "latitude": 18.9218,
        "longitude": 72.8329,
        "tier": "luxury",
        "total_rooms": 285,
        "avg_room_rate": 25000,
        "star_rating": 5,
        "room_categories": {"deluxe": 120, "suite": 80, "premier": 55, "presidential": 30},
    },
    # Delhi — Business
    {
        "name": "The Imperial New Delhi",
        "brand": "Imperial",
        "chain_group": "Independent",
        "city": "Delhi",
        "state": "Delhi",
        "country": "India",
        "latitude": 28.6129,
        "longitude": 77.2295,
        "tier": "luxury",
        "total_rooms": 232,
        "avg_room_rate": 18000,
        "star_rating": 5,
        "room_categories": {"deluxe": 100, "suite": 70, "heritage": 40, "presidential": 22},
    },
    # Bengaluru — Tech Hub
    {
        "name": "ITC Gardenia Bengaluru",
        "brand": "ITC Hotels",
        "chain_group": "ITC Limited",
        "city": "Bengaluru",
        "state": "Karnataka",
        "country": "India",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "tier": "upper_midscale",
        "total_rooms": 292,
        "avg_room_rate": 12000,
        "star_rating": 5,
        "room_categories": {"superior": 130, "executive": 90, "suite": 50, "club": 22},
    },
    # Jaipur — Heritage / Tourism
    {
        "name": "Rambagh Palace",
        "brand": "Taj",
        "chain_group": "Indian Hotels Company",
        "city": "Jaipur",
        "state": "Rajasthan",
        "country": "India",
        "latitude": 26.8962,
        "longitude": 75.8126,
        "tier": "luxury",
        "total_rooms": 78,
        "avg_room_rate": 35000,
        "star_rating": 5,
        "room_categories": {"palace": 35, "suite": 28, "royal": 15},
    },
    # Goa — Beach Resort
    {
        "name": "W Goa",
        "brand": "W Hotels",
        "chain_group": "Marriott International",
        "city": "Goa",
        "state": "Goa",
        "country": "India",
        "latitude": 15.4909,
        "longitude": 73.8278,
        "tier": "luxury",
        "total_rooms": 160,
        "avg_room_rate": 22000,
        "star_rating": 5,
        "room_categories": {"garden": 60, "sea_view": 50, "suite": 35, "villa": 15},
    },
    # Hyderabad — Business / Pharma Hub
    {
        "name": "Park Hyatt Hyderabad",
        "brand": "Park Hyatt",
        "chain_group": "Hyatt Hotels",
        "city": "Hyderabad",
        "state": "Telangana",
        "country": "India",
        "latitude": 17.4172,
        "longitude": 78.3697,
        "tier": "luxury",
        "total_rooms": 210,
        "avg_room_rate": 14000,
        "star_rating": 5,
        "room_categories": {"deluxe": 100, "executive": 60, "suite": 35, "presidential": 15},
    },
    # Chennai — Corporate / Medical Tourism
    {
        "name": "ITC Grand Chola Chennai",
        "brand": "ITC Hotels",
        "chain_group": "ITC Limited",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "country": "India",
        "latitude": 13.0098,
        "longitude": 80.2250,
        "tier": "luxury",
        "total_rooms": 545,
        "avg_room_rate": 11000,
        "star_rating": 5,
        "room_categories": {"superior": 260, "executive": 150, "suite": 85, "presidential": 50},
    },
    # Kolkata — Cultural Hub
    {
        "name": "The Oberoi Grand Kolkata",
        "brand": "Oberoi",
        "chain_group": "Oberoi Hotels",
        "city": "Kolkata",
        "state": "West Bengal",
        "country": "India",
        "latitude": 22.5726,
        "longitude": 88.3639,
        "tier": "luxury",
        "total_rooms": 209,
        "avg_room_rate": 15000,
        "star_rating": 5,
        "room_categories": {"deluxe": 90, "executive": 65, "suite": 35, "heritage": 19},
    },
    # Pune — Education / IT
    {
        "name": "JW Marriott Pune",
        "brand": "JW Marriott",
        "chain_group": "Marriott International",
        "city": "Pune",
        "state": "Maharashtra",
        "country": "India",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "tier": "upper_midscale",
        "total_rooms": 387,
        "avg_room_rate": 9500,
        "star_rating": 5,
        "room_categories": {"deluxe": 180, "executive": 110, "suite": 60, "club": 37},
    },
    # Ahmedabad — Industrial / Convention
    {
        "name": "The Grand Bhagwati Ahmedabad",
        "brand": "Grand Bhagwati",
        "chain_group": "Independent",
        "city": "Ahmedabad",
        "state": "Gujarat",
        "country": "India",
        "latitude": 23.0225,
        "longitude": 72.5714,
        "tier": "midscale",
        "total_rooms": 120,
        "avg_room_rate": 6500,
        "star_rating": 4,
        "room_categories": {"standard": 60, "executive": 35, "suite": 25},
    },
]


async def seed() -> None:
    """Create all seed properties in the database."""
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as db:
        from sqlalchemy import select, func, delete

        # Remove any existing seeded properties to allow re-seed
        existing = (await db.execute(select(func.count(Property.id)))).scalar() or 0
        if existing > 0:
            await db.execute(delete(Property))
            print(f"Removed {existing} existing properties — re-seeding...")

        for data in PROPERTIES:
            prop = Property(
                id=uuid.uuid4(),
                **data,
                property_metadata={
                    "source": "seed_script",
                    "seeded_at": datetime.utcnow().isoformat(),
                },
            )
            db.add(prop)

        await db.commit()

        # Verify
        result = await db.execute(select(func.count(Property.id)))
        count = result.scalar()
        print(f"[OK] Seeded {count} properties across India")
        print()
        print("Properties added:")
        for p in PROPERTIES:
            print(f"   * {p['name']} — {p['city']}, {p['state']} ({p['star_rating']}star, Rs.{p['avg_room_rate']:,}/night)")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
