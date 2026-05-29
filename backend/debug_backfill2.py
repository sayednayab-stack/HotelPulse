"""Debug: check exact Unsplash URLs and force parameter behavior."""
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

        # Find signals with "unsplash" in image_url
        for s in all_sigs:
            rd = s.raw_data
            if isinstance(rd, dict):
                img = rd.get("image_url")
                if img and "unsplash" in str(img).lower():
                    url = rd.get("url") or s.url
                    print(f"ID: {str(s.id)[:8]}")
                    print(f"  cat: {s.category.value if s.category else '?'}")
                    print(f"  title: {(s.title or '')[:50]}")
                    print(f"  image_url raw: {repr(img)[:100]}")
                    print(f"  starts with unsplash: {img.startswith('https://images.unsplash.com') if isinstance(img, str) else 'N/A'}")
                    print(f"  url in rd: {repr(rd.get('url'))[:60]}")
                    print(f"  sig.url: {repr(s.url)[:60]}")
                    print(f"  has 'url' key in rd: {'url' in rd}")
                    print()

                    # Stop after 3
                    if len([x for x in all_sigs if isinstance(x.raw_data, dict) and x.raw_data.get("image_url") and "unsplash" in str(x.raw_data["image_url"]).lower()]) > 136:
                        pass
                    break

        # Count total
        unsplash = [s for s in all_sigs if isinstance(s.raw_data, dict) and s.raw_data.get("image_url") and "unsplash" in str(s.raw_data["image_url"]).lower()]
        print(f"---")
        print(f"Total Unsplash signals: {len(unsplash)}")
        
        # Check the prefixes
        prefixes = set()
        for s in unsplash:
            img = s.raw_data.get("image_url", "")
            prefixes.add(img[:50])
        print(f"Unique URL prefixes (first 50 chars):")
        for p in sorted(prefixes)[:5]:
            print(f"  {p}")
            # Check if each matches the startswith check
            matches = sum(1 for s in unsplash if s.raw_data.get("image_url", "").startswith(p))
            print(f"    matches with startswith: {matches}/{len(unsplash)}")


asyncio.run(debug())
