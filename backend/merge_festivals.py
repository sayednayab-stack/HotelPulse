"""Merge city-specific festival signals into single consolidated entries.

For each group of festival signals with the same title + same event_start_date
(but different cities), keep one consolidated signal listing all cities and
delete the duplicates.
"""

import asyncio, sys
from collections import defaultdict, Counter
from app.database import async_session_factory
from app.models.signal import Signal
from sqlalchemy import select, delete
from datetime import datetime


async def merge_festivals():
    async with async_session_factory() as db:
        result = await db.execute(
            select(Signal)
            .where(Signal.category == "festival")
            .order_by(Signal.created_at.asc())
        )
        all_festivals = result.scalars().all()
        print(f"Total festival signals: {len(all_festivals)}")

        groups = defaultdict(list)
        for s in all_festivals:
            key = (s.title or "", str(s.event_start_date or ""))
            groups[key].append(s)

        to_delete = []
        to_update = []
        merged_count = 0

        for (title, date_str), members in groups.items():
            if len(members) < 2:
                continue

            keep = members[0]
            duplicates = members[1:]

            all_cities = []
            for s in members:
                if s.city and s.city not in all_cities:
                    all_cities.append(s.city)

            city_list = ", ".join(all_cities)
            keep.city = city_list
            keep.state = "All India"

            if all_cities:
                city_desc = ", ".join(all_cities[:5])
                if len(all_cities) > 5:
                    city_desc += f" and {len(all_cities) - 5} other locations"
                base_desc = keep.description or f"{title} - nationwide impact"
                if city_desc not in (keep.description or ""):
                    keep.description = f"Affecting {city_desc}. {base_desc}"

            max_impact = max((s.expected_impact_pct or 0) for s in members)
            keep.expected_impact_pct = max_impact
            max_strength = max((s.signal_strength or 0) for s in members)
            keep.signal_strength = max_strength
            max_confidence = max((s.confidence or 0) for s in members)
            keep.confidence = max_confidence

            to_update.append(keep)
            to_delete.extend(duplicates)
            merged_count += 1

            print(f"  Merged '{title}': {len(members)} entries -> 1 (cities: {city_list})")

        if not to_delete:
            print("\nNo duplicate festival groups found. Nothing to merge.")
            return

        print(f"\n--- Merging {merged_count} groups ---")
        print(f"  Signals to keep (updated): {len(to_update)}")
        print(f"  Signals to delete: {len(to_delete)}")

        for s in to_delete:
            await db.delete(s)
        for s in to_update:
            db.add(s)

        await db.commit()

        result2 = await db.execute(
            select(Signal).where(Signal.category == "festival")
        )
        remaining = result2.scalars().all()
        print(f"\n  Festival signals after merge: {len(remaining)} (was {len(all_festivals)})")
        print(f"  Removed: {len(all_festivals) - len(remaining)}")

        titles = Counter(s.title or "" for s in remaining)
        multi = {t: c for t, c in titles.items() if c > 1}
        if multi:
            print(f"\n  WARNING: Still have {len(multi)} titles with multiple entries:")
            for t, c in sorted(multi.items(), key=lambda x: -x[1]):
                cities = [s.city or "N/A" for s in remaining if (s.title or "") == t]
                print(f"    '{t}' x{c}: {cities}")
        else:
            print(f"\n  OK - All festival titles are unique!")

        # Also check no other categories have duplicates
        for cat in ["sports", "weather", "business", "corporate", "social_media"]:
            r = await db.execute(
                select(Signal).where(Signal.category == cat)
            )
            sigs = r.scalars().all()
            t_counts = Counter(s.title or "" for s in sigs)
            multi_t = {t: c for t, c in t_counts.items() if c > 1}
            if multi_t:
                print(f"  WARNING: {cat} has {len(multi_t)} repeating titles!")
                for t, c in sorted(multi_t.items(), key=lambda x: -x[1]):
                    print(f"    '{t}' x{c}")
        print("\nDone.")


if __name__ == "__main__":
    asyncio.run(merge_festivals())
