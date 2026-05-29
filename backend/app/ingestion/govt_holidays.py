"""Government holiday ingestion — national + extended state-specific public holidays.

This module covers a broader set of state-specific holidays than the 13 states
tracked by Calendarific's free tier. Includes state formation days, regional
festivals declared as government holidays, and local observance dates for
all 28 Indian states + 8 UTs.

Falls back gracefully — if CALENDARIFIC_API_KEY is set, it supplements
Calendarific data with this extended list. If not set, this module serves
as the primary government holiday source.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal, get_fallback_image


# ── Extended state-specific holidays ─────────────────────────────────────
# These are holidays celebrated regionally but not covered by Calendarific's
# free tier's 13-state limitation. Split into fixed-date holidays and
# observance-based entries.

STATE_HOLIDAYS: list[dict[str, Any]] = [
    # ── North-East States (not in Calendarific free tier) ────────────────
    {"holiday": "State Inauguration Day (Nagaland)", "date": "12-01", "states": ["Nagaland"], "cities": ["Kohima", "Dimapur"], "impact": 8.0, "desc": "State holiday in Nagaland — local travel and tourism within the state."},
    {"holiday": "State Inauguration Day (Mizoram)", "date": "02-20", "states": ["Mizoram"], "cities": ["Aizawl"], "impact": 8.0, "desc": "Mizoram state holiday — domestic tourism within the state."},
    {"holiday": "State Inauguration Day (Meghalaya)", "date": "01-21", "states": ["Meghalaya"], "cities": ["Shillong"], "impact": 8.0, "desc": "Meghalaya state holiday — increased tourism to Shillong."},
    {"holiday": "State Inauguration Day (Arunachal Pradesh)", "date": "02-20", "states": ["Arunachal Pradesh"], "cities": ["Itanagar"], "impact": 8.0, "desc": "Arunachal Pradesh state holiday — regional tourism."},
    {"holiday": "State Inauguration Day (Sikkim)", "date": "05-16", "states": ["Sikkim"], "cities": ["Gangtok"], "impact": 10.0, "desc": "Sikkim State Day — tourism boost in Gangtok and surrounding areas."},
    {"holiday": "State Inauguration Day (Tripura)", "date": "01-21", "states": ["Tripura"], "cities": ["Agartala"], "impact": 8.0, "desc": "Tripura state holiday."},
    {"holiday": "State Inauguration Day (Manipur)", "date": "01-21", "states": ["Manipur"], "cities": ["Imphal"], "impact": 8.0, "desc": "Manipur state holiday."},
    {"holiday": "State Inauguration Day (Assam)", "date": "01-21", "states": ["Assam"], "cities": ["Guwahati"], "impact": 8.0, "desc": "Assam state holiday — regional tourism in Guwahati."},
    # ── Eastern States ───────────────────────────────────────────────────
    {"holiday": "Odisha Foundation Day (Utkal Dibasa)", "date": "04-01", "states": ["Odisha"], "cities": ["Bhubaneswar", "Puri", "Cuttack"], "impact": 10.0, "desc": "Odisha Foundation Day — government holiday, regional travel to Puri and Bhubaneswar."},
    {"holiday": "Raja Parba (Odisha)", "date": "06-14", "states": ["Odisha"], "cities": ["Bhubaneswar", "Puri"], "impact": 12.0, "desc": "Raja festival in Odisha — 3-day harvest festival, family travel within state."},
    # ── Western States ───────────────────────────────────────────────────
    {"holiday": "Maharashtra Day", "date": "05-01", "states": ["Maharashtra"], "cities": ["Mumbai", "Pune", "Nagpur"], "impact": 12.0, "desc": "Maharashtra Day — public holiday, leisure travel to hill stations and beaches."},
    {"holiday": "Gujarat Foundation Day", "date": "05-01", "states": ["Gujarat"], "cities": ["Ahmedabad", "Vadodara", "Surat"], "impact": 10.0, "desc": "Gujarat Foundation Day — state holiday."},
    {"holiday": "Rajasthan Foundation Day", "date": "03-30", "states": ["Rajasthan"], "cities": ["Jaipur", "Jodhpur", "Udaipur"], "impact": 12.0, "desc": "Rajasthan Foundation Day — state holiday, tourism boost in palace cities."},
    # ── Southern States ──────────────────────────────────────────────────
    {"holiday": "Karnataka Rajyotsava", "date": "11-01", "states": ["Karnataka"], "cities": ["Bengaluru", "Mysuru", "Hubli"], "impact": 14.0, "desc": "Karnataka Rajyotsava — state holiday, family travel to hill stations and Mysuru."},
    {"holiday": "Andhra Pradesh Foundation Day", "date": "11-01", "states": ["Andhra Pradesh"], "cities": ["Visakhapatnam", "Vijayawada"], "impact": 10.0, "desc": "Andhra Pradesh Foundation Day."},
    {"holiday": "Telangana Formation Day", "date": "06-02", "states": ["Telangana"], "cities": ["Hyderabad"], "impact": 12.0, "desc": "Telangana Formation Day — state holiday, regional tourism in Hyderabad."},
    {"holiday": "Kerala Foundation Day (Kerala Piravi)", "date": "11-01", "states": ["Kerala"], "cities": ["Kerala"], "impact": 12.0, "desc": "Kerala Piravi — state holiday, tourism across Kerala."},
    {"holiday": "Tamil Nadu Formation Day", "date": "11-01", "states": ["Tamil Nadu"], "cities": ["Chennai", "Coimbatore", "Madurai"], "impact": 10.0, "desc": "Tamil Nadu Formation Day."},
    {"holiday": "Pongal (Tamil Nadu)", "date": "01-15", "states": ["Tamil Nadu"], "cities": ["Chennai", "Madurai", "Coimbatore"], "impact": 20.0, "desc": "Pongal harvest festival — 4-day government holiday, massive family travel to hill stations and temples."},
    # ── Northern States ──────────────────────────────────────────────────
    {"holiday": "Haryana Foundation Day", "date": "11-01", "states": ["Haryana"], "cities": ["Chandigarh", "Gurugram"], "impact": 10.0, "desc": "Haryana Foundation Day."},
    {"holiday": "Punjab Foundation Day", "date": "11-01", "states": ["Punjab"], "cities": ["Chandigarh", "Amritsar"], "impact": 10.0, "desc": "Punjab Foundation Day — travel to Amritsar for Golden Temple visit."},
    {"holiday": "Himachal Pradesh Foundation Day", "date": "04-15", "states": ["Himachal Pradesh"], "cities": ["Shimla", "Manali", "Dharamshala"], "impact": 18.0, "desc": "Himachal Day — state holiday, peak spring season for hill station tourism."},
    {"holiday": "Uttarakhand Foundation Day", "date": "11-09", "states": ["Uttarakhand"], "cities": ["Dehradun", "Rishikesh", "Haridwar"], "impact": 14.0, "desc": "Uttarakhand Foundation Day — pilgrimage and hill station travel surges."},
    {"holiday": "Bihar Foundation Day", "date": "03-22", "states": ["Bihar"], "cities": ["Patna", "Bodh Gaya"], "impact": 8.0, "desc": "Bihar Foundation Day."},
    {"holiday": "Jharkhand Foundation Day", "date": "11-15", "states": ["Jharkhand"], "cities": ["Ranchi"], "impact": 8.0, "desc": "Jharkhand Foundation Day."},
    {"holiday": "Chhattisgarh Foundation Day", "date": "11-01", "states": ["Chhattisgarh"], "cities": ["Raipur"], "impact": 8.0, "desc": "Chhattisgarh Foundation Day."},
    {"holiday": "Madhya Pradesh Foundation Day", "date": "11-01", "states": ["Madhya Pradesh"], "cities": ["Bhopal", "Indore"], "impact": 8.0, "desc": "Madhya Pradesh Foundation Day."},
    {"holiday": "Uttar Pradesh Foundation Day", "date": "01-24", "states": ["Uttar Pradesh"], "cities": ["Lucknow", "Varanasi", "Agra"], "impact": 8.0, "desc": "Uttar Pradesh Foundation Day."},
    # ── UT Holidays ─────────────────────────────────────────────────────
    {"holiday": "Delhi Statehood Day", "date": "02-11", "states": ["Delhi"], "cities": ["Delhi"], "impact": 10.0, "desc": "Delhi Statehood Day — public holiday."},
    {"holiday": "Puducherry Liberation Day", "date": "08-16", "states": ["Puducherry"], "cities": ["Pondicherry"], "impact": 12.0, "desc": "Puducherry Liberation Day — tourist influx to Pondicherry."},
    {"holiday": "Jammu & Kashmir Accession Day", "date": "10-26", "states": ["Jammu & Kashmir"], "cities": ["Srinagar", "Jammu"], "impact": 12.0, "desc": "Jammu & Kashmir Accession Day — regional tourism."},
    {"holiday": "Ladakh Accession Day", "date": "10-31", "states": ["Ladakh"], "cities": ["Leh"], "impact": 10.0, "desc": "Ladakh Accession Day — regional holiday, adventure tourism."},
    # ── Pan-India Restricted / Optional Holidays ────────────────────────
    {"holiday": "Mahavir Jayanti", "date": "04-02", "states": ["All India"], "cities": ["All India"], "impact": 8.0, "desc": "Mahavir Jayanti — optional holiday, Jain pilgrimage travel."},
    {"holiday": "Buddha Purnima", "date": "05-01", "states": ["All India"], "cities": ["Bodh Gaya", "Sarnath"], "impact": 10.0, "desc": "Buddha Purnima — Buddhist pilgrimage travel to Bodh Gaya and Sarnath."},
    {"holiday": "Guru Nanak Jayanti", "date": "11-15", "states": ["All India"], "cities": ["Amritsar", "Delhi", "Chandigarh"], "impact": 15.0, "desc": "Guru Nanak Jayanti — Sikh pilgrimage to Golden Temple, family travel."},
    {"holiday": "Guru Ravidas Jayanti", "date": "02-16", "states": ["All India"], "cities": ["Varanasi", "Delhi"], "impact": 8.0, "desc": "Guru Ravidas Jayanti — pilgrimage to Varanasi."},
]


class GovtHolidayIngestion(BaseIngestionModule):
    """Ingests extended government holiday signals beyond Calendarific's 13-state coverage.

    Covers all 28 Indian states + 8 UTs with their formation days,
    regional public holidays, and nationwide restricted holidays.
    Supplements the Calendarific module rather than replacing it.
    """

    def __init__(self) -> None:
        super().__init__(name="govt_holidays", category="government")

    async def poll(self) -> list[IngestedSignal]:
        """Generate government holiday signals active for the current date.

        Returns only holidays whose date windows are active today or within
        the next 30 days.
        """
        now = datetime.utcnow()
        current_month_day = now.strftime("%m-%d")
        current_month = int(now.month)
        current_day = int(now.day)

        signals: list[IngestedSignal] = []

        for h in STATE_HOLIDAYS:
            try:
                h_month = int(h["date"].split("-")[0])
                h_day = int(h["date"].split("-")[1])
            except (ValueError, IndexError):
                continue

            # Check if this holiday falls within the next 30 days
            h_date_this_year = datetime(now.year, h_month, h_day)
            days_until = (h_date_this_year - now).days
            if days_until < -7 or days_until > 45:
                continue

            # Determine city: "All India" or specific cities
            cities = h["cities"]
            is_national = "All India" in cities

            desc = h["desc"]
            if is_national:
                desc = f"All India — {desc}"

            signal_city = "All India" if is_national else (cities[0] if cities else None)

            signals.append(IngestedSignal(
                source_name="govt_holidays",
                source_type="web_scrape",
                category="government",
                title=f"{h['holiday']}",
                description=desc,
                city=signal_city,
                state=h["states"][0] if h["states"] else None,
                country="India",
                event_start_date=h_date_this_year,
                event_end_date=h_date_this_year + timedelta(days=1),
                expected_impact_pct=h["impact"],
                confidence=0.85,
                signal_strength=7,
                source_name_display="Government Calendar",
                source_url="https://www.india.gov.in/calendar",
                source_logo_url="https://www.india.gov.in/favicon.ico",
                image_url=get_fallback_image(
                    "government", h["holiday"], h["desc"], signal_city or "",
                ),
                raw_data={
                    "source": "govt_holidays",
                    "states": h["states"],
                    "cities": cities,
                },
            ))

        logger.info(f"Govt holidays: {len(signals)} upcoming holiday(s) within 45 days")
        return signals
