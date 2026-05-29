"""Check raw_data structure for signals in the database."""
import asyncio
import sys
sys.path.insert(0, ".")

from app.database import async_session_factory
from app.models.signal import Signal
from sqlalchemy import select


async def check():
    async with async_session_factory() as db:
        result = await db.execute(
            select(Signal).where(Signal.raw_data.isnot(None)).limit(10)
        )
        sigs = result.scalars().all()
        for sig in sigs:
            rd = sig.raw_data
            img = rd.get("image_url") if isinstance(rd, dict) else None
            print(f"ID: {sig.id}")
            print(f"  Title: {sig.title[:40] if sig.title else 'N/A'}")
            print(f"  raw_data type: {type(rd).__name__}")
            if isinstance(rd, dict):
                print(f"  raw_data keys: {list(rd.keys())[:10]}")
                print(f"  raw_data.image_url: {repr(img)[:100]}")
                print(f"  raw_data has 'url': {'url' in rd}")
            else:
                print(f"  NOT A DICT: {repr(rd)[:100]}")
            print()

        # Also count totals
        total = await db.execute(select(Signal))
        all_sigs = total.scalars().all()
        with_img = sum(1 for s in all_sigs if isinstance(s.raw_data, dict) and s.raw_data.get("image_url"))
        with_unsplash = sum(1 for s in all_sigs if isinstance(s.raw_data, dict) and isinstance(s.raw_data.get("image_url"), str) and "unsplash" in s.raw_data["image_url"].lower())
        without_img = sum(1 for s in all_sigs if isinstance(s.raw_data, dict) and not s.raw_data.get("image_url"))
        null_raw = sum(1 for s in all_sigs if s.raw_data is None)
        print(f"=== Totals ===")
        print(f"Total signals: {len(all_sigs)}")
        print(f"With image_url in raw_data: {with_img}")
        print(f"  Of which Unsplash: {with_unsplash}")
        print(f"Without image_url in raw_data: {without_img}")
        print(f"Null raw_data: {null_raw}")


asyncio.run(check())
