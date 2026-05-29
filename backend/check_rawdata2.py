"""Check raw_data content for signals - excluding list_signals on-the-fly fallbacks."""
import asyncio
import sys
sys.path.insert(0, ".")

from app.database import async_session_factory
from app.models.signal import Signal
from sqlalchemy import select


async def check():
    async with async_session_factory() as db:
        total = await db.execute(select(Signal))
        all_sigs = total.scalars().all()

        unsplash_in_rd = 0
        real_in_rd = 0
        no_img_in_rd = 0
        null_rd = 0
        has_url_in_rd = 0
        no_url_and_no_img = 0
        rd_has_url = 0

        for s in all_sigs:
            rd = s.raw_data
            if rd is None:
                null_rd += 1
                continue
            if not isinstance(rd, dict):
                continue

            img = rd.get("image_url")
            url = rd.get("url") or s.url

            if img:
                if isinstance(img, str) and "unsplash" in img.lower():
                    unsplash_in_rd += 1
                else:
                    real_in_rd += 1
            else:
                no_img_in_rd += 1
                if url and "://" in url:
                    has_url_in_rd += 1
                else:
                    no_url_and_no_img += 1

            if url and "://" in url:
                rd_has_url += 1

        print(f"Total signals: {len(all_sigs)}")
        print(f"Null raw_data: {null_rd}")
        print()
        print(f"With image_url in raw_data: {unsplash_in_rd + real_in_rd}")
        print(f"  Real/OG images in raw_data: {real_in_rd}")
        print(f"  Unsplash images in raw_data: {unsplash_in_rd}")
        print(f"No image_url in raw_data: {no_img_in_rd}")
        print(f"  Of which have URL: {has_url_in_rd}")
        print(f"  Of which no URL (template): {no_url_and_no_img}")
        print(f"Signals with URL in raw_data: {rd_has_url}")


asyncio.run(check())
