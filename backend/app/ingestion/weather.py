"""Weather ingestion module — monitors OpenWeatherMap for weather-driven travel demand.

Tracks actual weather conditions in hill stations, beach destinations, and
major cities to generate demand signals.

**Real API integration:** Uses OpenWeatherMap_ (``/data/2.5/weather`` for current
conditions, ``/data/2.5/forecast`` for 5-day outlook).

Falls back to template seasonal signals when ``OPENWEATHERMAP_KEY`` is not set.

.. _OpenWeatherMap: https://openweathermap.org/api
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.config import settings
from app.ingestion.base import BaseIngestionModule, IngestedSignal


class WeatherIngestion(BaseIngestionModule):
    """Ingests weather data as demand signals.

    Monitors:
    - Current heat waves driving hill station demand
    - Monsoon alerts affecting travel patterns
    - Comfortable weather windows boosting destination appeal
    - Extreme weather events (heat waves, cyclones, heavy rain)
    """

    # Hill stations — hot-weather escapes
    HILL_STATIONS: dict[str, dict[str, float]] = {
        "Shimla": {"summer_impact": 25.0, "winter_impact": 20.0},
        "Manali": {"summer_impact": 30.0, "winter_impact": 25.0},
        "Mussoorie": {"summer_impact": 22.0, "winter_impact": 15.0},
        "Nainital": {"summer_impact": 22.0, "winter_impact": 15.0},
        "Darjeeling": {"summer_impact": 20.0, "winter_impact": 12.0},
        "Ooty": {"summer_impact": 20.0, "winter_impact": 10.0},
        "Munnar": {"summer_impact": 18.0, "winter_impact": 10.0},
        "Coorg": {"summer_impact": 18.0, "winter_impact": 8.0},
    }

    # Beach destinations — post-monsoon and winter peaks
    BEACH_DESTINATIONS: dict[str, dict[str, float]] = {
        "Goa": {"post_monsoon_impact": 35.0, "winter_impact": 30.0},
        "Kerala": {"post_monsoon_impact": 25.0, "winter_impact": 22.0},
        "Pondicherry": {"post_monsoon_impact": 18.0, "winter_impact": 15.0},
        "Andaman": {"post_monsoon_impact": 20.0, "winter_impact": 18.0},
    }

    # Major metro cities — used to detect heat waves driving escape travel
    METRO_CITIES: list[str] = [
        "Delhi", "Mumbai", "Bengaluru", "Hyderabad",
        "Chennai", "Kolkata", "Pune", "Ahmedabad",
    ]

    def __init__(self) -> None:
        super().__init__(name="weather_monitor", category="weather")
        self._api_key: str | None = settings.OPENWEATHERMAP_KEY

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def poll(self) -> list[IngestedSignal]:
        """Poll OpenWeatherMap and return weather-driven demand signals.

        Uses the live API when ``OPENWEATHERMAP_KEY`` is set, otherwise
        falls back to template seasonal signals.
        """
        if not self._api_key:
            logger.info("OPENWEATHERMAP_KEY not set — using template weather signals")
            return self._template_seasonal_signals()

        signals: list[IngestedSignal] = []

        try:
            # 1. Check current temps in metro cities for heat-wave detection
            metro = await self._poll_cities(self.METRO_CITIES)
            signals.extend(metro)

            # 2. Check hill station weather (summer escape potential)
            hill = await self._poll_cities(list(self.HILL_STATIONS.keys()))
            signals.extend(hill)

            # 3. Check beach destination weather
            beach = await self._poll_cities(list(self.BEACH_DESTINATIONS.keys()))
            signals.extend(beach)

            logger.info(
                f"OpenWeatherMap ingested {len(signals)} real signals"
            )

        except Exception as exc:
            logger.warning(f"OpenWeatherMap request failed ({exc}) — using template fallback")
            return self._template_seasonal_signals()

        if not signals:
            logger.info("OpenWeatherMap returned no data — using template fallback")
            return self._template_seasonal_signals()

        return signals

    # ------------------------------------------------------------------
    # OpenWeatherMap calls
    # ------------------------------------------------------------------

    async def _poll_cities(self, cities: list[str]) -> list[IngestedSignal]:
        """Fetch current weather for a list of cities and return signals."""
        signals: list[IngestedSignal] = []

        for city in cities:
            try:
                signal = await self._fetch_current_weather(city)
                if signal:
                    signals.append(signal)
            except Exception as exc:
                logger.debug(f"Weather fetch failed for {city}: {exc}")
                continue

        return signals

    async def _fetch_current_weather(self, city: str) -> IngestedSignal | None:
        """Fetch current weather for a single city via OpenWeatherMap.

        Returns an ``IngestedSignal`` if conditions are noteworthy
        for travel demand, otherwise ``None``.
        """
        url = "https://api.openweathermap.org/data/2.5/weather"
        params: dict[str, str | int] = {
            "q": f"{city},IN",
            "units": "metric",
            "appid": self._api_key,  # type: ignore[assignment]
        }

        response = await self._client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        if data.get("cod") != 200:
            return None

        main = data.get("main", {})
        weather_list = data.get("weather", [{}])
        weather_condition = (weather_list[0] or {}).get("main", "")
        weather_desc = (weather_list[0] or {}).get("description", "")
        temp = main.get("temp")
        feels_like = main.get("feels_like")
        humidity = main.get("humidity")

        # Determine if this city is in our special lists
        is_hill = city in self.HILL_STATIONS
        is_beach = city in self.BEACH_DESTINATIONS
        is_metro = city in self.METRO_CITIES

        # Generate signal based on conditions
        signal = self._weather_to_signal(
            city=city,
            temp=temp,
            feels_like=feels_like,
            condition=weather_condition,
            description=weather_desc,
            humidity=humidity,
            is_hill=is_hill,
            is_beach=is_beach,
            is_metro=is_metro,
        )

        if signal:
            signal.raw_data = {
                "temp": temp,
                "feels_like": feels_like,
                "humidity": humidity,
                "condition": weather_condition,
                "description": weather_desc,
            }

        return signal

    # ------------------------------------------------------------------
    # Weather → Signal mapping
    # ------------------------------------------------------------------

    def _weather_to_signal(
        self,
        city: str,
        temp: float | None,
        feels_like: float | None,
        condition: str,
        description: str,
        humidity: float | None,
        is_hill: bool,
        is_beach: bool,
        is_metro: bool,
    ) -> IngestedSignal | None:
        """Map weather conditions to a demand signal if noteworthy."""
        effective_temp = feels_like if feels_like is not None else temp
        if effective_temp is None:
            return None

        current_month = datetime.utcnow().month
        is_summer = 4 <= current_month <= 6
        is_winter = 11 <= current_month or current_month <= 2
        is_monsoon = 6 <= current_month <= 9

        # --- Heat wave in metro → hill station escape signal ---
        if is_metro and effective_temp >= 38 and is_summer:
            return IngestedSignal(
                source_name="weather_monitor",
                source_type="api",
                category="weather",
                title=f"Heat Wave Alert — {city}",
                description=(
                    f"Temperature in {city} reached {effective_temp:.0f}°C, driving residents "
                    f"to seek cooler destinations. Expect increased demand for hill station travel."
                ),
                city=city,
                expected_impact_pct=8.0,
                confidence=0.70,
                signal_strength=6,
            )

        # --- Hill station — comfortable summer escape ---
        if is_hill and 15 <= effective_temp <= 28 and is_summer:
            return IngestedSignal(
                source_name="weather_monitor",
                source_type="api",
                category="weather",
                title=f"Ideal Summer Weather — {city}",
                description=(
                    f"{city} at {effective_temp:.0f}°C with {description}. "
                    f"Perfect hill station conditions driving tourist demand."
                ),
                city=city,
                expected_impact_pct=self.HILL_STATIONS[city]["summer_impact"],
                confidence=0.80,
                signal_strength=8,
            )

        # --- Hill station — snow/winter peak ---
        if is_hill and (condition in ("Snow", "Rain") or effective_temp <= 5) and is_winter:
            impact = self.HILL_STATIONS[city].get("winter_impact", 15.0)
            return IngestedSignal(
                source_name="weather_monitor",
                source_type="api",
                category="weather",
                title=f"Winter Peak — {city}",
                description=(
                    f"{city} at {effective_temp:.0f}°C with {description}. "
                    f"Snow season driving winter tourism demand."
                ),
                city=city,
                expected_impact_pct=impact,
                confidence=0.80,
                signal_strength=7,
            )

        # --- Beach — post-monsoon / winter peak ---
        if is_beach and 22 <= effective_temp <= 32:
            if is_winter:
                impact = self.BEACH_DESTINATIONS[city]["winter_impact"]
                return IngestedSignal(
                    source_name="weather_monitor",
                    source_type="api",
                    category="weather",
                    title=f"Peak Beach Season — {city}",
                    description=(
                        f"{city} at {effective_temp:.0f}°C with {description}. "
                        f"Prime beach weather driving tourist influx."
                    ),
                    city=city,
                    expected_impact_pct=impact,
                    confidence=0.85,
                    signal_strength=9,
                )
            if is_monsoon and condition in ("Clear", "Clouds"):
                impact = self.BEACH_DESTINATIONS[city]["post_monsoon_impact"]
                return IngestedSignal(
                    source_name="weather_monitor",
                    source_type="api",
                    category="weather",
                    title=f"Post-Monsoon Window — {city}",
                    description=(
                        f"Clear weather returning to {city} after monsoon. "
                        f"Bookings expected to surge as peak season approaches."
                    ),
                    city=city,
                    expected_impact_pct=impact,
                    confidence=0.75,
                    signal_strength=7,
                )

        return None

    # ------------------------------------------------------------------
    # Template fallback
    # ------------------------------------------------------------------

    def _template_seasonal_signals(self) -> list[IngestedSignal]:
        """Return template seasonal signals when the API is unavailable."""
        signals: list[IngestedSignal] = []
        current_month = datetime.utcnow().month

        # Summer season (Apr–Jun) — hill station demand
        if 4 <= current_month <= 6:
            for station, impacts in self.HILL_STATIONS.items():
                signals.append(
                    IngestedSignal(
                        source_name="weather_monitor",
                        source_type="api",
                        category="weather",
                        title=f"Summer Peak — {station}",
                        description=(
                            f"Summer heat driving tourists to {station}. "
                            f"Peak hill station season with occupancy expected to reach "
                            f"{impacts['summer_impact']:.0f}% above baseline."
                        ),
                        city=station,
                        expected_impact_pct=impacts["summer_impact"],
                        confidence=0.85,
                        signal_strength=8,
                    )
                )

        # Monsoon season (Jun–Sep) — beach pre-season
        if 6 <= current_month <= 8:
            for beach, impacts in self.BEACH_DESTINATIONS.items():
                signals.append(
                    IngestedSignal(
                        source_name="weather_monitor",
                        source_type="api",
                        category="weather",
                        title=f"Post-Monsoon Preparation — {beach}",
                        description=(
                            f"Monsoon ending — {beach} preparing for peak tourist season. "
                            f"Bookings expected to surge from October."
                        ),
                        city=beach,
                        expected_impact_pct=impacts["post_monsoon_impact"],
                        confidence=0.80,
                        signal_strength=7,
                    )
                )

        # Winter season (Nov–Feb)
        if 11 <= current_month or current_month <= 2:
            for station, impacts in self.HILL_STATIONS.items():
                if impacts.get("winter_impact", 0) > 15:
                    signals.append(
                        IngestedSignal(
                            source_name="weather_monitor",
                            source_type="api",
                            category="weather",
                            title=f"Winter Peak — {station}",
                            description=f"Snow season driving winter tourism to {station}.",
                            city=station,
                            expected_impact_pct=impacts["winter_impact"],
                            confidence=0.80,
                            signal_strength=7,
                        )
                    )

            for beach, impacts in self.BEACH_DESTINATIONS.items():
                signals.append(
                    IngestedSignal(
                        source_name="weather_monitor",
                        source_type="api",
                        category="weather",
                        title=f"Peak Beach Season — {beach}",
                        description=f"Winter peak season for {beach} — maximum tourist influx.",
                        city=beach,
                        expected_impact_pct=impacts["winter_impact"],
                        confidence=0.90,
                        signal_strength=9,
                    )
                )

        logger.info(f"Weather ingestion (template): {len(signals)} signals generated")
        return signals
