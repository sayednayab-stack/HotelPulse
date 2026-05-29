"""Weather ingestion — uses Open-Meteo (free, no API key required, unlimited).

Replaces the previous wttr.in integration. Fetches real current weather for
Indian hotel cities via the Open-Meteo API (api.open-meteo.com) and generates
demand signals based on conditions (heat waves, hill station peaks,
beach season, monsoon windows).

Open-Meteo uses WMO weather codes and requires lat/lon coordinates.
See: https://open-meteo.com/en/docs
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from loguru import logger

from app.ingestion.base import BaseIngestionModule, IngestedSignal


# ── City → coordinates mapping ──────────────────────────────────────────
# Sourced from Open-Meteo's built-in geocoding (lat/lon verified).
# All Indian cities tracked by HotelPulse.

CITY_COORDS: dict[str, tuple[float, float]] = {
    # Metros
    "Delhi":       (28.6139,  77.2090),
    "Mumbai":      (19.0760,  72.8777),
    "Bengaluru":   (12.9716,  77.5946),
    "Hyderabad":   (17.3850,  78.4867),
    "Chennai":     (13.0827,  80.2707),
    "Kolkata":     (22.5726,  88.3639),
    "Pune":        (18.5204,  73.8567),
    "Ahmedabad":   (23.0225,  72.5714),
    # Hill stations
    "Shimla":      (31.1048,  77.1734),
    "Manali":      (32.2432,  77.1892),
    "Mussoorie":   (30.4598,  78.0642),
    "Nainital":    (29.3919,  79.4542),
    "Darjeeling":  (27.0360,  88.2627),
    "Ooty":        (11.4064,  76.6932),
    "Munnar":      (10.0892,  77.0598),
    "Coorg":       (12.3375,  75.8069),
    # Beach destinations
    "Goa":         (15.4909,  73.8278),
    "Pondicherry": (11.9416,  79.8083),
    "Kerala":      (10.8505,  76.2711),  # Kochi
}

# WMO weather codes → human-readable description & rain/snow classification
# https://www.nodc.noaa.gov/archive/arc0021/0002199/1.1/data/0-data/HTML/WMO-CODE/WMO4677.HTM
WMO_DESCRIPTIONS: dict[int, str] = {
    0:  "Clear sky",
    1:  "Mainly clear",
    2:  "Partly cloudy",
    3:  "Overcast",
    45: "Foggy",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def _is_rainy(code: int) -> bool:
    """Rain, drizzle, freezing rain, or rain showers."""
    return code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82)


def _is_snowing(code: int) -> bool:
    """Snowfall, snow grains, or snow showers."""
    return code in (71, 73, 75, 77, 85, 86)


# ── Unsplash weather photos as fallback cover images ─────────────────────
# Curated high-quality Unsplash photos matching each weather condition.
# Used as image_url for weather signals (Open-Meteo has no image API).

WMO_UNSPLASH_IMAGES: dict[int, str] = {
    # Clear / Sunny
    0:  "https://images.unsplash.com/photo-1500382017468-9049fed747ef?w=400&q=80&fit=crop",
    1:  "https://images.unsplash.com/photo-1500382017468-9049fed747ef?w=400&q=80&fit=crop",
    # Partly cloudy
    2:  "https://images.unsplash.com/photo-1504639725590-34d0984388bd?w=400&q=80&fit=crop",
    # Overcast
    3:  "https://images.unsplash.com/photo-1501630834273-4b5604d2ee31?w=400&q=80&fit=crop",
    # Foggy
    45: "https://images.unsplash.com/photo-1485236715568-3f0ef1b99f5b?w=400&q=80&fit=crop",
    48: "https://images.unsplash.com/photo-1485236715568-3f0ef1b99f5b?w=400&q=80&fit=crop",
    # Drizzle
    51: "https://images.unsplash.com/photo-1438953652882-5e0c16c9a149?w=400&q=80&fit=crop",
    53: "https://images.unsplash.com/photo-1438953652882-5e0c16c9a149?w=400&q=80&fit=crop",
    55: "https://images.unsplash.com/photo-1438953652882-5e0c16c9a149?w=400&q=80&fit=crop",
    56: "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400&q=80&fit=crop",
    57: "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400&q=80&fit=crop",
    # Rain
    61: "https://images.unsplash.com/photo-1428592953211-077101b2021b?w=400&q=80&fit=crop",
    63: "https://images.unsplash.com/photo-1428592953211-077101b2021b?w=400&q=80&fit=crop",
    65: "https://images.unsplash.com/photo-1519692933481-e162a57d6721?w=400&q=80&fit=crop",
    66: "https://images.unsplash.com/photo-1517202383675-eb0a6e27775f?w=400&q=80&fit=crop",
    67: "https://images.unsplash.com/photo-1517202383675-eb0a6e27775f?w=400&q=80&fit=crop",
    # Snow
    71: "https://images.unsplash.com/photo-1478265409131-1f941a3f39be?w=400&q=80&fit=crop",
    73: "https://images.unsplash.com/photo-1478265409131-1f941a3f39be?w=400&q=80&fit=crop",
    75: "https://images.unsplash.com/photo-1516431883659-655f741b6649?w=400&q=80&fit=crop",
    77: "https://images.unsplash.com/photo-1516431883659-655f741b6649?w=400&q=80&fit=crop",
    # Rain showers
    80: "https://images.unsplash.com/photo-1534274988757-a28bf1a57c17?w=400&q=80&fit=crop",
    81: "https://images.unsplash.com/photo-1534274988757-a28bf1a57c17?w=400&q=80&fit=crop",
    82: "https://images.unsplash.com/photo-1534274988757-a28bf1a57c17?w=400&q=80&fit=crop",
    # Snow showers
    85: "https://images.unsplash.com/photo-1516431883659-655f741b6649?w=400&q=80&fit=crop",
    86: "https://images.unsplash.com/photo-1516431883659-655f741b6649?w=400&q=80&fit=crop",
    # Thunderstorm
    95: "https://images.unsplash.com/photo-1605727216801-e27ce1d0cc28?w=400&q=80&fit=crop",
    96: "https://images.unsplash.com/photo-1605727216801-e27ce1d0cc28?w=400&q=80&fit=crop",
    99: "https://images.unsplash.com/photo-1605727216801-e27ce1d0cc28?w=400&q=80&fit=crop",
}

# Context-specific Unsplash photos for broader weather scenarios
_UNSPLASH_SCENES: dict[str, str] = {
    "heat_wave":    "https://images.unsplash.com/photo-1561484930-998b6a7b22e8?w=400&q=80&fit=crop",
    "mountain":     "https://images.unsplash.com/photo-1464822759023-fed622ff2c3b?w=400&q=80&fit=crop",
    "beach":        "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?w=400&q=80&fit=crop",
}


def _weather_image_url(code: int, city: str) -> str:
    """Return an Unsplash photo URL matching the WMO weather code & city context.

    For hill stations and beach destinations, picks a scenic landscape photo
    that evokes the destination rather than just the raw weather condition.
    Falls back to a mountain landscape as a generic weather photo.
    """
    if city:
        # Hill stations → mountain/landscape photo
        if city in ("Shimla", "Manali", "Mussoorie", "Nainital", "Darjeeling", "Ooty", "Munnar", "Coorg"):
            return _UNSPLASH_SCENES["mountain"]
        # Beach destinations → coastal photo
        if city in ("Goa", "Kerala", "Pondicherry"):
            return _UNSPLASH_SCENES["beach"]
    # All other cities → weather-condition photo (fallback to mountain)
    return WMO_UNSPLASH_IMAGES.get(code) or _UNSPLASH_SCENES["mountain"]


# ── Month-based season helpers ──────────────────────────────────────────

def _is_summer(month: int) -> bool:
    return 4 <= month <= 6


def _is_winter(month: int) -> bool:
    return month >= 11 or month <= 2


def _is_monsoon(month: int) -> bool:
    return 6 <= month <= 9


# ── Ingestion module ────────────────────────────────────────────────────

class WeatherIngestion(BaseIngestionModule):
    """Ingests real weather data via Open-Meteo (free, unlimited, no key).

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
        """Fetch real weather from Open-Meteo and return demand signals."""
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
                logger.debug(f"Open-Meteo fetch failed for {city}: {exc}")
                continue

        logger.info(f"Weather (Open-Meteo): {len(signals)} demand signals generated")

        if not signals:
            logger.warning("Open-Meteo returned no usable signals — using seasonal fallback")
            return self._template_seasonal_signals()

        return signals

    async def _fetch_city_weather(self, city: str) -> IngestedSignal | None:
        """Fetch current weather for a city from Open-Meteo."""
        coords = CITY_COORDS.get(city)
        if not coords:
            logger.debug(f"No coordinates for {city}, skipping")
            return None

        lat, lon = coords
        url = "https://api.open-meteo.com/v1/forecast"
        params: dict[str, str | float] = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,weather_code",
            "timezone": "auto",
        }

        response = await self._client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        current = data.get("current", {})
        temp_c = float(current.get("temperature_2m", 25))
        humidity = int(current.get("relative_humidity_2m", 60))
        code = int(current.get("weather_code", 0))
        desc = WMO_DESCRIPTIONS.get(code, "Unknown")

        month = datetime.utcnow().month

        is_hill  = city in self.HILL_STATIONS
        is_beach = city in self.BEACH_DESTINATIONS
        is_metro = city in self.METRO_CITIES

        summer  = _is_summer(month)
        winter  = _is_winter(month)
        monsoon = _is_monsoon(month)
        rainy   = _is_rainy(code)
        snowing = _is_snowing(code)

        # Heat wave in metro → hill station escape demand
        if is_metro and temp_c >= 38 and summer:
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
                source_name_display="Open-Meteo",
                source_url="https://open-meteo.com",
                source_logo_url="https://open-meteo.com/favicon.ico",
                image_url=_UNSPLASH_SCENES["heat_wave"],
                raw_data={"temp_c": temp_c, "humidity": humidity, "desc": desc, "code": code},
            )

        # Hill station — ideal summer escape conditions
        if is_hill and 12 <= temp_c <= 26 and summer:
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
                source_name_display="Open-Meteo",
                source_url="https://open-meteo.com",
                source_logo_url="https://open-meteo.com/favicon.ico",
                image_url=_UNSPLASH_SCENES["mountain"],
                raw_data={"temp_c": temp_c, "humidity": humidity, "desc": desc},
            )

        # Hill station — snow season
        if is_hill and (snowing or temp_c <= 5) and winter:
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
                source_name_display="Open-Meteo",
                source_url="https://open-meteo.com",
                source_logo_url="https://open-meteo.com/favicon.ico",
                image_url=_weather_image_url(code, city),
                raw_data={"temp_c": temp_c, "is_snowing": snowing, "code": code},
            )

        # Beach destination — peak season (winter clear weather)
        if is_beach and 22 <= temp_c <= 33 and not rainy and winter:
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
                source_name_display="Open-Meteo",
                source_url="https://open-meteo.com",
                source_logo_url="https://open-meteo.com/favicon.ico",
                image_url=_UNSPLASH_SCENES["beach"],
                raw_data={"temp_c": temp_c, "humidity": humidity, "desc": desc},
            )

        # Beach — post-monsoon window opening
        if is_beach and not rainy and monsoon and temp_c <= 32:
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
                source_name_display="Open-Meteo",
                source_url="https://open-meteo.com",
                source_logo_url="https://open-meteo.com/favicon.ico",
                image_url=_weather_image_url(code, city),
                raw_data={"temp_c": temp_c, "desc": desc},
            )

        return None

    def _template_seasonal_signals(self) -> list[IngestedSignal]:
        """Seasonal fallback when Open-Meteo is unreachable."""
        signals: list[IngestedSignal] = []
        month = datetime.utcnow().month

        if _is_summer(month):
            for station, impacts in self.HILL_STATIONS.items():
                signals.append(IngestedSignal(
                    source_name="weather_monitor", source_type="api", category="weather",
                    title=f"Summer Peak — {station}",
                    description=f"Summer heat driving tourists to {station}.",
                    city=station,
                    expected_impact_pct=impacts["summer_impact"],
                    confidence=0.70, signal_strength=7,
                    source_name_display="Open-Meteo",
                    source_url="https://open-meteo.com",
                    source_logo_url="https://open-meteo.com/favicon.ico",
                    image_url=_UNSPLASH_SCENES["mountain"],
                ))

        if _is_winter(month):
            for beach, impacts in self.BEACH_DESTINATIONS.items():
                signals.append(IngestedSignal(
                    source_name="weather_monitor", source_type="api", category="weather",
                    title=f"Peak Beach Season — {beach}",
                    description=f"Winter peak season for {beach}.",
                    city=beach,
                    expected_impact_pct=impacts["winter_impact"],
                    confidence=0.80, signal_strength=8,
                    source_name_display="Open-Meteo",
                    source_url="https://open-meteo.com",
                    source_logo_url="https://open-meteo.com/favicon.ico",
                    image_url=_UNSPLASH_SCENES["beach"],
                ))

        return signals
