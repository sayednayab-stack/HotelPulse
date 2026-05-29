"""Debug: check exactly why force backfill isn't updating Unsplash signals."""
import asyncio
import sys
sys.path.insert(0, ".")

from app.database import async_session_factory
from app.models.signal import Signal
from sqlalchemy import select


async def debug():
    async with async_session_factory() as db:
        result = await db.execute(select(Signal).where(Signal.raw_data.isnot(None)))
        all_sigs = result.scalars().all()

        # Find signals with Unsplash images in raw_data
        unsplash = []
        for s in all_sigs:
            rd = s.raw_data
            if isinstance(rd, dict):
                img = rd.get("image_url")
                if img and "unsplash" in str(img).lower():
                    url = rd.get("url") or s.url
                    has_url = bool(url and "://" in str(url))
                    unsplash.append({
                        "id": str(s.id)[:8],
                        "cat": s.category.value if s.category else "?",
                        "title": (s.title or "")[:40],
                        "raw_img_url": (img or "")[:80],
                        "has_url_in_rd": "url" in rd,
                        "has_sig_url": bool(s.url),
                        "article_url": (url or "NONE")[:60],
                        "source_id": str(s.source_id)[:8] if s.source_id else "?",
                    })

        print(f"Signals with Unsplash images in raw_data: {len(unsplash)}")
        print()
        
        # Show a sample
        for s in unsplash[:10]:
            print(f"  [{s['cat']:12}] {s['title']}")
            print(f"      raw_img: {s['raw_img_url']}")
            print(f"      article_url: {s['article_url']}")
            print(f"      has_url_in_rd={s['has_url_in_rd']} has_sig_url={s['has_sig_url']}")
            print()

        # Count how many Unsplash signals also have a URL in raw_data or sig.url
        with_url = [s for s in unsplash if s['article_url'] and "://" in s['article_url']]
        without_url = [s for s in unsplash if not s['article_url'] or "://" not in s['article_url']]
        print(f"Unsplash WITH article URL: {len(with_url)}")
        print(f"Unsplash WITHOUT article URL: {len(without_url)}")
        print()
        
        if without_url:
            print("Sample of those without URL (should go to no_url_fallback):")
            for s in without_url[:5]:
                print(f"  [{s['cat']:12}] {s['title']}")
        if with_url:
            print("Sample of those WITH URL (would go to to_backfill for OG fetch):")
            for s in with_url[:5]:
                print(f"  [{s['cat']:12}] {s['title']} -> {s['article_url']}")


asyncio.run(debug())
