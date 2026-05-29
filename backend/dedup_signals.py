"""Remove duplicate signals -- same article ingested multiple times."""
import asyncio
import sys
sys.path.insert(0, ".")

from app.database import async_session_factory
from app.models.signal import Signal
from sqlalchemy import select
from collections import defaultdict


def _s(text):
    """Safe encode for Windows console."""
    if text is None:
        return ""
    return str(text).encode("ascii", errors="replace").decode("ascii")


async def dedup():
    async with async_session_factory() as db:
        result = await db.execute(select(Signal).order_by(Signal.created_at.asc()))
        all_sigs = result.scalars().all()

        total_before = len(all_sigs)
        to_delete_ids = set()
        groups_removed = 0

        # Type 1: Same title + same non-empty URL (same article ingested multiple times)
        same_title_url = defaultdict(list)
        for s in all_sigs:
            if s.url and "://" in s.url:
                same_title_url[(_s(s.title or ""), s.url)].append(s)

        for (title, url), sigs in same_title_url.items():
            if len(sigs) < 2:
                continue
            keep = sigs[0]
            for dup in sigs[1:]:
                to_delete_ids.add(dup.id)
            groups_removed += 1
            print(f"  [URL] x{len(sigs)}: {title[:50]} -- keep {str(keep.id)[:8]} (url: {url[:50]})")

        # Type 2: Same title + same city + same date + no URL (template duplicates)
        same_tmpl = defaultdict(list)
        for s in all_sigs:
            if not s.url or "://" not in s.url:
                same_tmpl[(_s(s.title or ""), _s(s.city or ""), _s(str(s.event_start_date or "")))].append(s)

        for (title, city, date), sigs in same_tmpl.items():
            if len(sigs) < 2:
                continue
            keep = sigs[0]
            for dup in sigs[1:]:
                to_delete_ids.add(dup.id)
            groups_removed += 1
            print(f"  [TMPL] x{len(sigs)}: {title[:40]} / {city or '?'} / {date[:10] if date else '?'} -- keep {str(keep.id)[:8]}")

        if not to_delete_ids:
            print("No duplicates found.")
            return

        # Execute deletion
        from sqlalchemy import delete
        delete_stmt = delete(Signal).where(Signal.id.in_(to_delete_ids))
        await db.execute(delete_stmt)
        await db.commit()

        print(f"\nTotal before: {total_before}")
        print(f"Duplicate groups: {groups_removed}")
        print(f"Signals deleted: {len(to_delete_ids)}")

        # Verify
        result2 = await db.execute(select(Signal))
        remaining = len(result2.scalars().all())
        print(f"Total after: {remaining}")
        print(f"Reduction: {total_before - remaining}")
        return to_delete_ids


asyncio.run(dedup())
