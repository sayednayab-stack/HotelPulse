"""One-time migration: stagger created_at/detected_at for existing signals.

Root cause: Python's datetime.utcnow() stores microsecond-precision
timestamps in SQLite, but JavaScript's Date.getTime() only has
millisecond precision. Multiple signals within the same **millisecond**
get the same sort key, and the UUIDv4 tiebreaker gives random ordering.

This script finds groups of signals where created_at truncates to the
same millisecond value, and staggers them by 1ms per signal so that
descending datetime sorting gives correct insertion order.
"""

import asyncio
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.config import settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker


def truncate_to_ms(ts_str: str) -> str:
    """Truncate '2026-05-29 12:47:50.924480' to '2026-05-29 12:47:50.924'."""
    # SQLite stores timestamps as strings like '2026-05-29 12:47:50.924480'
    # Truncate to millisecond precision (3 decimal digits)
    if "." not in ts_str:
        return ts_str + ".000"
    base, frac = ts_str.rsplit(".", 1)
    return base + "." + frac[:3].ljust(3, "0")


async def stagger() -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    async with async_session() as db:
        # Fetch ALL signals ordered by created_at ASC (oldest first)
        result = await db.execute(
            text("SELECT id, category, created_at, detected_at FROM signals ORDER BY created_at ASC")
        )
        rows = result.all()
        print(f"Total signals: {len(rows)}")

        # Group by millisecond-truncated created_at
        groups: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
        for r in rows:
            ts = r.created_at
            ms_key = truncate_to_ms(ts)
            groups[ms_key].append((r.id, r.created_at, r.detected_at))

        # Filter to groups with >1 signal (needs staggering)
        multi_groups = {k: v for k, v in groups.items() if len(v) > 1}
        total_to_stagger = sum(len(g) for g in multi_groups.values())
        print(f"Groups sharing the same millisecond: {len(multi_groups)}")
        print(f"Total signals to stagger: {total_to_stagger}")

        if total_to_stagger == 0:
            print("No signals need staggering. Exiting.")
            await engine.dispose()
            return

        # Print summary of largest groups
        for ms_key, sigs in sorted(multi_groups.items(), key=lambda x: -len(x[1]))[:5]:
            print(f"  ms={ms_key}: {len(sigs)} signals")

        # For each group, stagger by 1ms per signal (keeping original order)
        updated = 0
        for ms_key, sigs in multi_groups.items():
            # Parse the base timestamp (truncated)
            base_dt = datetime.strptime(ms_key, "%Y-%m-%d %H:%M:%S.%f")
            for i, (sig_id, orig_created, orig_detected) in enumerate(sigs):
                new_ts = base_dt + timedelta(milliseconds=i)
                new_ts_str = new_ts.strftime("%Y-%m-%d %H:%M:%S.%f")

                # Only stagger detected_at if it originally matched created_at (within same millisecond)
                new_detected = orig_detected
                if orig_detected and truncate_to_ms(orig_detected) == ms_key:
                    new_detected = new_ts_str

                await db.execute(
                    text("UPDATE signals SET created_at = :created, detected_at = :detected WHERE id = :id"),
                    {"created": new_ts_str, "detected": new_detected, "id": sig_id},
                )
                updated += 1

                if updated % 200 == 0:
                    print(f"  ... staggered {updated}/{total_to_stagger}")

        await db.commit()
        print(f"\nDone! Staggered {updated} signals across {len(multi_groups)} groups")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(stagger())
