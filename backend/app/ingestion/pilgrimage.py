"""Pilgrimage season ingestion — major Indian yatra/tirth schedules.

Tracks the largest pilgrimage circuits that drive massive hotel demand:

- **Amarnath Yatra** (Jul–Aug) — 500K+ pilgrims to Jammu & Kashmir
- **Vaishno Devi** (year-round, peak Mar–Oct) — 10M+ annual pilgrims
- **Sabarimala** (Nov–Jan) — 50M+ annual pilgrims to Kerala
- **Pandharpur Wari** (Jun–Jul) — 1M+ pilgrims to Maharashtra
- **Char Dham Yatra** (May–Oct) — Badrinath, Kedarnath, Gangotri, Yamunotri
- **Kumbh Mela / Ardh Kumbh** (rotating every 3/6/12 years)
- **Rath Yatra** (Jun–Jul, Puri) — 1M+ visitors to Odisha
- **Pushkar Fair** (Nov) — Camel fair & pilgrimage
- **Shirdi** (year-round, peak Aug–Dec) — 10M+ annual pilgrims
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal, get_fallback_image


# ── Pilgrimage calendar ──────────────────────────────────────────────────

PILGRIMAGE_CALENDAR: list[dict[str, Any]] = [
    # ── Amarnath Yatra ───────────────────────────────────────────────────
    {
        "name": "Amarnath Yatra",
        "start_month": 7, "start_day": 1,
        "end_month": 8, "end_day": 31,
        "impact": 35.0,
        "cities": ["Srinagar", "Jammu"],
        "desc": "Amarnath Yatra — 500,000+ pilgrims visit the ice lingam cave shrine in Jammu & Kashmir. Hotels in Srinagar, Pahalgam, and Baltal see full occupancy during the 60-day yatra period.",
        "peak_cities": "Srinagar, Pahalgam",
    },
    # ── Vaishno Devi ─────────────────────────────────────────────────────
    {
        "name": "Vaishno Devi Yatra (Peak Season)",
        "start_month": 3, "start_day": 1,
        "end_month": 10, "end_day": 31,
        "impact": 20.0,
        "cities": ["Jammu", "Katra"],
        "desc": "Vaishno Devi peak season — 10M+ annual pilgrims. Katra hotels operate at 90%+ occupancy during Mar–Oct. Weekend surges are significant.",
        "peak_cities": "Katra, Jammu",
    },
    {
        "name": "Vaishno Devi Navratri Special",
        "start_month": 3, "start_day": 25,
        "end_month": 4, "end_day": 5,
        "impact": 30.0,
        "cities": ["Jammu", "Katra"],
        "desc": "Vaishno Devi during Navratri — pilgrim volume doubles. Hotels in Katra book out 2–3 weeks in advance.",
        "peak_cities": "Katra",
    },
    # ── Sabarimala ───────────────────────────────────────────────────────
    {
        "name": "Sabarimala Mandala Pooja",
        "start_month": 11, "start_day": 15,
        "end_month": 1, "end_day": 20,
        "impact": 28.0,
        "cities": ["Kerala", "Kochi", "Thiruvananthapuram"],
        "desc": "Sabarimala Mandala Pooja season — 50M+ pilgrims over 2 months. Hotels across Kerala, especially in Pathanamthitta, Kottayam, and Kochi see massive demand.",
        "peak_cities": "Kerala",
    },
    # ── Pandharpur Wari ─────────────────────────────────────────────────
    {
        "name": "Pandharpur Wari (Ashadhi Ekadashi)",
        "start_month": 6, "start_day": 15,
        "end_month": 7, "end_day": 15,
        "impact": 22.0,
        "cities": ["Pune", "Solapur"],
        "desc": "Pandharpur Wari — 1M+ pilgrims walk 200+ km to Pandharpur. Hotels in Pune and along the route see significant occupancy during the 20-day period.",
        "peak_cities": "Pune, Pandharpur",
    },
    # ── Char Dham Yatra ─────────────────────────────────────────────────
    {
        "name": "Char Dham Yatra (Badrinath, Kedarnath, Gangotri, Yamunotri)",
        "start_month": 5, "start_day": 1,
        "end_month": 10, "end_day": 31,
        "impact": 30.0,
        "cities": ["Rishikesh", "Haridwar", "Dehradun"],
        "desc": "Char Dham Yatra season — millions of pilgrims travel to Badrinath, Kedarnath, Gangotri, and Yamunotri. Gateway cities Rishikesh and Haridwar see peak occupancy all season.",
        "peak_cities": "Rishikesh, Haridwar",
    },
    {
        "name": "Kedarnath Yatra (Peak)",
        "start_month": 5, "start_day": 15,
        "end_month": 6, "end_day": 30,
        "impact": 35.0,
        "cities": ["Rishikesh", "Haridwar"],
        "desc": "Kedarnath Yatra peak — May–June sees the highest footfall. Helicopter services and hotels in the region book months in advance.",
        "peak_cities": "Rishikesh, Rudraprayag",
    },
    # ── Puri Rath Yatra ──────────────────────────────────────────────────
    {
        "name": "Puri Rath Yatra",
        "start_month": 6, "start_day": 20,
        "end_month": 7, "end_day": 15,
        "impact": 25.0,
        "cities": ["Puri", "Bhubaneswar"],
        "desc": "Puri Rath Yatra — 1M+ visitors to Puri over 10 days. Hotels in Puri and Bhubaneswar reach full occupancy during the Rath Yatra week.",
        "peak_cities": "Puri",
    },
    # ── Pushkar Fair ─────────────────────────────────────────────────────
    {
        "name": "Pushkar Camel Fair",
        "start_month": 11, "start_day": 10,
        "end_month": 11, "end_day": 20,
        "impact": 25.0,
        "cities": ["Jaipur", "Ajmer"],
        "desc": "Pushkar Fair — international tourist magnet. Hotels in Pushkar, Jaipur, and Ajmer see peak pricing and occupancy during the 10-day festival.",
        "peak_cities": "Jaipur, Pushkar",
    },
    # ── Shirdi ───────────────────────────────────────────────────────────
    {
        "name": "Shirdi Sai Baba Pilgrimage (Peak: Aug–Dec)",
        "start_month": 8, "start_day": 1,
        "end_month": 12, "end_day": 31,
        "impact": 18.0,
        "cities": ["Nashik", "Pune"],
        "desc": "Shirdi peak pilgrimage season — 10M+ annual visitors. Hotels in Shirdi, Nashik, and Ahmednagar see consistent high demand Aug–Dec.",
        "peak_cities": "Shirdi",
    },
    {
        "name": "Shirdi — Guru Purnima Special",
        "start_month": 7, "start_day": 10,
        "end_month": 7, "end_day": 20,
        "impact": 22.0,
        "cities": ["Nashik", "Pune"],
        "desc": "Guru Purnima at Shirdi — 500K+ pilgrims visit on this single day. Hotels book out weeks in advance.",
        "peak_cities": "Shirdi",
    },
    # ── Tirupati (year-round) ───────────────────────────────────────────
    {
        "name": "Tirupati Balaji (Year-Round, Peak Season)",
        "start_month": 9, "start_day": 1,
        "end_month": 12, "end_day": 31,
        "impact": 22.0,
        "cities": ["Tirupati", "Tirumala"],
        "desc": "Tirupati peak season Sep–Dec. Annual Brahmotsavam in Sep drives 500K+ visitors. Hotels in Tirupati and nearby cities reach full capacity.",
        "peak_cities": "Tirupati, Tirumala",
    },
    # ── Kumbh Mela (rotating) ────────────────────────────────────────────
    {
        "name": "Kumbh Mela / Ardh Kumbh Prayagraj",
        "start_month": 1, "start_day": 1,
        "end_month": 3, "end_day": 31,
        "impact": 40.0,
        "cities": ["Prayagraj", "Varanasi"],
        "desc": "Kumbh Mela in Prayagraj — largest human gathering on earth (50M+). Hotels in Prayagraj, Varanasi, and nearby cities have zero vacancy throughout the event.",
        "peak_cities": "Prayagraj, Varanasi",
        "special_event": True,
    },
    # ── Ajmer Sharif ─────────────────────────────────────────────────────
    {
        "name": "Ajmer Sharif Urs",
        "start_month": 5, "start_day": 1,
        "end_month": 5, "end_day": 10,
        "impact": 18.0,
        "cities": ["Jaipur", "Ajmer"],
        "desc": "Ajmer Sharif Urs — 500K+ pilgrims visit the dargah. Hotels in Ajmer and Jaipur see significant demand during the Urs period.",
        "peak_cities": "Ajmer",
    },
    # ── Maha Shivratri (specific city peaks) ─────────────────────────────
    {
        "name": "Maha Shivratri — Ujjain & Varanasi",
        "start_month": 2, "start_day": 15,
        "end_month": 3, "end_day": 10,
        "impact": 22.0,
        "cities": ["Ujjain", "Varanasi"],
        "desc": "Maha Shivratri — 1M+ pilgrims in Ujjain (Mahakaleshwar) and Varanasi (Kashi Vishwanath). Hotels in both temple cities book out fully.",
        "peak_cities": "Ujjain, Varanasi",
    },
]


class PilgrimageIngestion(BaseIngestionModule):
    """Ingests pilgrimage season demand signals.

    Tracks the largest Indian pilgrimage circuits with date windows,
    city-level targeting, and occupancy impact estimates.

    Each yatra includes its peak cities and typical pilgrim volumes
    so hotels know the scale of demand to expect.
    """

    def __init__(self) -> None:
        super().__init__(name="pilgrimage_calendar", category="pilgrimage")

    async def poll(self) -> list[IngestedSignal]:
        """Generate pilgrimage signals active for the current date.

        Returns one signal per pilgrimage event per affected city.
        """
        now = datetime.utcnow()
        current_month = now.month
        current_day = now.day

        signals: list[IngestedSignal] = []

        for p in PILGRIMAGE_CALENDAR:
            sm, sd = p["start_month"], p["start_day"]
            em, ed = p["end_month"], p["end_day"]

            # Check if current date falls within the yatra window
            try:
                start = datetime(now.year, sm, sd)
                # Handle year-end wrapping (e.g. Nov–Jan)
                end = datetime(now.year, em, ed)
                if end < start:
                    end = end.replace(year=now.year + 1)
            except (ValueError, TypeError):
                continue

            if not (start <= now <= end):
                continue

            is_national = "All India" in p["cities"]

            for city in p["cities"]:
                signal_city = "All India" if is_national else city

                signals.append(IngestedSignal(
                    source_name="pilgrimage_calendar",
                    source_type="web_scrape",
                    category="pilgrimage",
                    title=p["name"],
                    description=f"{p['desc']} Peak cities: {p['peak_cities']}.",
                    city=signal_city if not is_national else None,
                    country="India",
                    event_start_date=start,
                    event_end_date=end,
                    expected_impact_pct=p["impact"],
                    confidence=0.85,
                    signal_strength=8,
                    source_name_display="Pilgrimage Calendar",
                    source_url="https://www.tourism.gov.in",
                    source_logo_url="https://www.tourism.gov.in/favicon.ico",
                    image_url=get_fallback_image(
                        "tourism", p["name"], p["desc"], city if not is_national else "",
                    ),
                    raw_data={
                        "source": "pilgrimage_calendar",
                        "peak_cities": p["peak_cities"],
                        "special_event": p.get("special_event", False),
                    },
                ))

        logger.info(f"Pilgrimage calendar: {len(signals)} active yatra signal(s)")
        return signals
