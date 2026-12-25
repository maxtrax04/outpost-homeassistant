"""Sample data (a made-up place) and a server to read it from."""

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.outpost.const import DOMAIN

URL = "http://outpost.test:8088"
WEATHER_URL = f"{URL}/data/weather.json"


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/."""


@pytest.fixture
def weather() -> dict[str, Any]:
    """Return a weather.json, as Outpost 2026.12 writes it."""
    return {
        "schema_version": 1,
        "status": "ok",
        "app": "Outpost",
        "version": "2026.12.2",
        "provider": "auto",
        "sources": {
            "weather": {"id": "nws", "name": "National Weather Service (weather.gov)"},
            "alerts": {"id": "nws", "name": "National Weather Service (weather.gov)"},
            "fill": None,
            "air_quality": {"id": "cams", "name": "CAMS via Open-Meteo.com"},
        },
        "location": "Cinder Flats",
        "coordinates": {"latitude": 10.0, "longitude": 20.0},
        "timezone": "America/Chicago",
        "generated_at": "2026-11-12T15:04:05+00:00",
        "update_interval_seconds": 60,
        "units": {
            "system": "imperial",
            "temperature": "°F",
            "speed": "mph",
            "pressure": "inHg",
            "distance": "mi",
            "precipitation": "in",
        },
        "current": {
            "temperature": 50,
            "feels_like": 47,
            "condition": "Partly Cloudy",
            "icon": "partly-cloudy-night",
            "humidity": 60,
            "wind_speed": 10,
            "wind_gust": None,
            "wind_direction": 280,
            "dew_point": 36,
            "observed_at": "2026-11-12T14:55:00+00:00",
            "pressure": 30.0,
            "uv_index": 1,
            "visibility": 10.0,
        },
        "forecast": [
            {
                "day": "2026-11-12",
                "high": 59,
                "low": 41,
                "condition": "Rain",
                "icon": "rain",
                "precipitation_chance": 70,
                "precipitation": 0.5,
                "uv_index": 2,
            },
            {
                "day": "2026-11-13",
                "high": 50,
                "low": 32,
                "condition": "?",
                "icon": "new-icon",
                "precipitation_chance": None,
                "precipitation": None,
                "uv_index": None,
            },
        ],
        "hourly": [
            {
                "time": f"2026-11-12T{hour}:00:00+00:00",
                "end": f"2026-11-12T{hour + 1}:00:00+00:00",
                "temperature": 50,
                "condition": "Clear",
                "icon": "sunny",
                "precipitation_chance": 0,
                "precipitation": 0.0,
                "wind_speed": 5,
                "wind_direction": 90,
            }
            for hour in (14, 15, 16)
        ],
        "alerts": [
            {
                "title": "Wind Warning",
                "description": "Hold on to your hat.",
                "severity": "severe",
                "onset": None,
                "expires": "2026-11-13T00:00:00+00:00",
                "uri": None,
            },
        ],
        "air_quality": {
            "index": 38,
            "scale": "us",
            "category": "good",
            "level": 0,
            "us_aqi": 38,
            "european_aqi": 20,
            "pm2_5": 5.3,
            "pm10": 5.6,
            "ozone": 51.0,
            "nitrogen_dioxide": 17.0,
            "sulphur_dioxide": 0.6,
            "carbon_monoxide": 169.0,
            "pollen": None,
        },
        "last_error": None,
    }


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    """Return an added server."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Outpost Cinder Flats", data={"url": URL}, entry_id="abc"
    )
    entry.add_to_hass(hass)
    return entry
