"""Initialize the database schema for development (creates tables).

Run this before starting the backend when using SQLite:
    python init_db.py
"""

import asyncio
from app.database import engine, Base
from app.models import Property, Booking, Signal, SignalSource, Forecast, ForecastAction, ForecastSignalLink  # noqa: F401


async def init():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✓ Database tables created successfully")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(init())
