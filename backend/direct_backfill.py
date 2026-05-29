"""Run backfill logic directly against the database, bypassing the server."""
import asyncio
import sys
sys.path.insert(0, ".")

from app.database import async_session_factory
from app.models.signal import Signal
from app.ingestion.base import fetch_og_image, get_fallback_image
from sqlalchemy import select


def safe(text):
    """Safely encode output for Windows console."""
    if text is None:
        return "None"
    return str(text).encode("ascii", errors="replace").decode("ascii")


async def force_backfill():
    async with async_session_factory() as db:
        result = await db.execute(select(Signal).where(Signal.raw_data.isnot(None)))
        all_signals = result.scalars().all()
        
        total = len(all_signals)
        updated = 0
        already_real_og = 0
        force_cleared = 0
        to_backfill = []
        no_url_fallback = []
        
        for sig in all_signals:
            rd = sig.raw_data
            if not isinstance(rd, dict):
                continue
            
            curr_img = rd.get("image_url")
            
            if curr_img and curr_img.startswith("https://images.unsplash.com"):
                rd = dict(rd)
                rd.pop("image_url", None)
                sig.raw_data = rd
                curr_img = None
                force_cleared += 1
            
            if curr_img:
                already_real_og += 1
                continue  # skip - already has real OG image
            
            article_url = rd.get("url") or sig.url
            if not article_url or "://" not in article_url:
                no_url_fallback.append(sig)
            else:
                to_backfill.append(sig)
        
        print(f"Total signals: {total}")
        print(f"Force cleared (Unsplash to regenerate): {force_cleared}")
        print(f"Already have real OG images (skipped): {already_real_og}")
        print(f"Needing OG fetch (have URL): {len(to_backfill)}")
        print(f"Needing fallback (no URL, template): {len(no_url_fallback)}")
        
        for sig in no_url_fallback:
            sig.raw_data = dict(sig.raw_data, image_url=get_fallback_image(
                sig.category.value, sig.title or "", sig.description or "", sig.city or "",
            ))
            updated += 1
        
        print(f"\nUpdated with new diverse fallbacks: {updated}")
        
        if updated > 0:
            await db.commit()
            print("UPDATES COMMITTED TO DATABASE!")
            
            # Show a sample of new images
            print("\nSample of new fallback images:")
            count = 0
            for sig in no_url_fallback[:10]:
                rd = sig.raw_data
                title = safe(sig.title)[:40]
                cat = safe(sig.category.value)[:12]
                img = safe(rd.get("image_url", ""))[:80]
                print(f"  [{cat:12}] {title:40} -> {img}")
                count += 1
        else:
            print("No updates needed.")


asyncio.run(force_backfill())
