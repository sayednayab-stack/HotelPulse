"""Weather ingestion — uses wttr.in (free, no API key required).

Fetches real current weather for Indian hotel cities and generates
demand signals based on conditions (heat waves, hill station peaks,
beach season, monsoon windows).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal


class WeatherIngestion(BaseIngestionModule):
    """Ingests real weather data via wttr.in (no API key needed).

    Monitors:
    - Heat waves in metros driving hill station demand
    - Comfortable weather windows in hill stations (summer escape)
    - Snow/winter peaks for hill tourism
    - Beach season conditions
    """

    HILL_STATIONS: dict[str, dict[str, float]] = {
        "Shimla":     {"summer_impact": 25.0, "winter_impact": 20.0},
        "Manali":     {"summer_impact": 30.0, "winter_impact": 25.0},
        "Mussoorie":  {"summer_impact": 22.0, "winter_impact": 15.0},
        "Nainital":   {"summer_impact": 22.0, "winter_impact": 15.0},
        "Darjeeling": {"summer_impact": 20.0, "winter_impact": 12.0},
        "Ooty":       {"summer_impact": 20.0, "winter_impact": 10.0},
        "Munnar":     {"summer_impact": 18.0, "winter_impact": 10.0},
        "Coorg":      {"summer_impact": 18.0, "winter_impact": 8.0},
    }

    BEACH_DESTINATIONS: dict[str, dict[str, float]] = {
        "Goa":         {"post_monsoon_impact": 35.0, "winter_impact": 30.0},
        "Kerala":      {"post_monsoon_impact": 25.0, "winter_impact": 22.0},
        "Pondicherry": {"post_monsoon_impact": 18.0, "winter_impact": 15.0},
    }

    METRO_CITIES: list[str] = [
        "Delhi", "Mumbai", "Bengaluru", "Hyderabad",
        "Chennai", "Kolkata", "Pune", "Ahmedabad",
    ]

    def __init__(self) -> None:
        super().__init__(name="weather_monitor", category="weather")

    async def poll(self) -> list[IngestedSignal]:
        """Fetch real weather from wttr.in and return demand signals."""
        signals: list[IngestedSignal] = []

        all_cities = (
            self.METRO_CITIES
            + list(self.HILL_STATIONS.keys())
            + list(self.BEACH_DESTINATIONS.keys())
        )

        for city in all_cities:
            try:
                signal = await self._fetch_city_weather(city)
                if signal:
                    signals.append(signal)
            except Exception as exc:
                logger.debug(f"wttr.in fetch failed for {city}: {exc}")
                continue

        logger.info(f"Weather (wttr.in): {len(signals)} demand signals generated")

        if not signals:
            logger.warning("wttr.in returned no usable signals — using seasonal fallback")
            return self._template_seasonal_signals()

        return signals

    async def _fetch_city_weather(self, city: str) -> IngestedSignal | None:
        """Fetch current weather for a city from wttr.in and convert to a signal."""
        url = f"https://wttr.in/{city}?format=j1"
        response = await self._client.get(
            url, headers={"User-Agent": "HotelPulse/1.0"}, follow_redirects=True
        )
        response.raise_for_status()
        data = response.json()

        cond = data.get("current_condition", [{}])[0]
        temp_c = float(cond.get("FeelsLikeC") or cond.get("temp_C") or 25)
        humidity = int(cond.get("humidity") or 60)
        desc = (cond.get("weatherDesc") or [{}])[0].get("value", "Clear")
        # wttr.in weather codes: 395/371/338/335=snow, 302/299/296=rain, 200=thunder, 113=sunny
        code = int(cond.get("weatherCode") or 113)

        is_hill  = city in self.HILL_STATIONS
        is_beach = city in self.BEACH_DESTINATIONS
        is_metro = city in self.METRO_CITIES

        is_summer  = 4 <= datetime.utcnow().month <= 6
        is_winter  = datetime.utcnow().month >= 11 or datetime.utcnow().month <= 2
        is_monsoon = 6 <= datetime.utcnow().month <= 9
        is_snowing = code in (395, 371, 338, 335, 332, 329, 326, 323)
        is_rainy   = code in (302, 299, 296, 293, 266, 263, 260, 248)

        # Heat wave in metro → hill station escape demand
        if is_metro and temp_c >= 38 and is_summer:
            return IngestedSignal(
                source_name="weather_monitor", source_type="api", category="weather",
                title=f"Heat Wave Alert — {city} ({temp_c:.0f}°C)",
                description=(
                    f"Feels-like temperature in {city} hit {temp_c:.0f}°C with {desc.lower()}. "
                    f"Extreme heat is pushing residents toward hill stations and cooler destinations."
                ),
                city=city,
                expected_impact_pct=10.0,
                confidence=0.75,
                signal_strength=7,
                raw_data={"temp_c": temp_c, "humidity": humidity, "desc": desc, "code": code},
            )

        # Hill station — ideal summer escape conditions
        if is_hill and 12 <= temp_c <= 26 and is_summer:
            impacts = self.HILL_STATIONS[city]
            return IngestedSignal(
                source_name="weather_monitor", source_type="api", category="weather",
                title=f"Ideal Summer Weather — {city} ({temp_c:.0f}°C)",
                description=(
                    f"{city} at a comfortable {temp_c:.0f}°C with {desc.lower()} — "
                    f"perfect summer escape from plains heat. Tourist demand expected to peak."
                ),
                city=city,
                expected_impact_pct=impacts["summer_impact"],
                confidence=0.85,
                signal_strength=8,
                raw_data={"temp_c": temp_c, "humidity": humidity, "desc": desc},
            )

        # Hill station — snow season
        if is_hill and (is_snowing or temp_c <= 5) and is_winter:
            impacts = self.HILL_STATIONS[city]
            return IngestedSignal(
                source_name="weather_monitor", source_type="api", category="weather",
                title=f"Snow Season Active — {city} ({temp_c:.0f}°C)",
                description=(
                    f"{city} reporting {desc.lower()} at {temp_c:.0f}°C. "
                    f"Snow season is driving winter tourism bookings."
                ),
                city=city,
                expected_impact_pct=impacts["winter_impact"],
                confidence=0.80,
                signal_strength=7,
                raw_data={"temp_c": temp_c, "is_snowing": is_snowing, "code": code},
            )

        # Beach destination — peak season (winter clear weather)
        if is_beach and 22 <= temp_c <= 33 and not is_rainy and is_winter:
            impacts = self.BEACH_DESTINATIONS[city]
            return IngestedSignal(
                source_name="weather_monitor", source_type="api", category="weather",
                title=f"Peak Beach Season — {city} ({temp_c:.0f}°C, {desc})",
                description=(
                    f"{city} at {temp_c:.0f}°C with {desc.lower()} and {humidity}% humidity. "
                    f"Prime beach weather — tourist influx at seasonal peak."
                ),
                city=city,
                expected_impact_pct=impacts["winter_impact"],
                confidence=0.90,
                signal_strength=9,
                raw_data={"temp_c": temp_c, "humidity": humidity, "desc": desc},
            )

        # Beach — post-monsoon window opening
        if is_beach and not is_rainy and is_monsoon and temp_c <= 32:
            impacts = self.BEACH_DESTINATIONS[city]
            return IngestedSignal(
                source_name="weather_monitor", source_type="api", category="weather",
                title=f"Post-Monsoon Window — {city}",
                description=(
                    f"Clear weather returning to {city} ({temp_c:.0f}°C, {desc.lower()}). "
                    f"Bookings expected to surge as peak season approaches."
                ),
                city=city,
                expected_impact_pct=impacts["post_monsoon_impact"],
                confidence=0.75,
                signal_strength=7,
                raw_data={"temp_c": temp_c, "desc": desc},
            )

        return None

    def _template_seasonal_signals(self) -> list[IngestedSignal]:
        """Seasonal fallback when wttr.in is unreachable."""
        signals: list[IngestedSignal] = []
        month = datetime.utcnow().month

        if 4 <= month <= 6:
            for station, impacts in self.HILL_STATIONS.items():
                signals.append(IngestedSignal(
                    source_name="weather_monitor", source_type="api", category="weather",
                    title=f"Summer Peak — {station}",
                    description=f"Summer heat driving tourists to {station}.",
                    city=station,
                    expected_impact_pct=impacts["summer_impact"],
                    confidence=0.70, signal_strength=7,
                ))

        if month >= 11 or month <= 2:
            for beach, impacts in self.BEACH_DESTINATIONS.items():
                signals.append(IngestedSignal(
                    source_name="weather_monitor", source_type="api", category="weather",
                    title=f"Peak Beach Season — {beach}",
                    description=f"Winter peak season for {beach}.",
                    city=beach,
                    expected_impact_pct=impacts["winter_impact"],
                    confidence=0.80, signal_strength=8,
                ))

        return signals
