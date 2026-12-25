"""What the entities show."""

import copy

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.outpost.const import SCAN_INTERVAL
from custom_components.outpost.diagnostics import async_get_config_entry_diagnostics
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er

from .conftest import WEATHER_URL

pytestmark = pytest.mark.freeze_time("2026-11-12T15:10:00+00:00")


async def setup(hass, aioclient_mock, entry, data) -> None:
    aioclient_mock.get(WEATHER_URL, json=data)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def update(hass, aioclient_mock, freezer, **answer) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(WEATHER_URL, **answer)
    freezer.tick(SCAN_INTERVAL)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def forecast(hass, kind: str) -> list[dict]:
    answer = await hass.services.async_call(
        "weather",
        "get_forecasts",
        {"entity_id": "weather.outpost", "type": kind},
        blocking=True,
        return_response=True,
    )
    return answer["weather.outpost"]["forecast"]


async def test_weather(hass, aioclient_mock, entry, weather) -> None:
    await setup(hass, aioclient_mock, entry, weather)
    state = hass.states.get("weather.outpost")
    assert state.state == "partlycloudy"
    # The test's Home Assistant is metric; Outpost's readings are imperial
    assert state.attributes["temperature"] == 10.0
    assert state.attributes["wind_bearing"] == 280
    assert state.attributes["attribution"] == "National Weather Service (weather.gov)"

    days = await forecast(hass, "daily")
    # Midnight in the location's time zone, so the day's name is right there
    assert days[0]["datetime"] == "2026-11-12T06:00:00+00:00"
    assert (days[0]["condition"], days[0]["temperature"], days[0]["templow"]) == (
        "rainy",
        15.0,
        5.0,
    )
    assert days[0]["precipitation"] == pytest.approx(12.7)
    assert days[1]["condition"] is None  # an icon added in a later Outpost

    hours = await forecast(hass, "hourly")
    assert [hour["datetime"][11:13] for hour in hours] == ["15", "16"]  # 14:00 is over


async def test_sensors(hass, aioclient_mock, entry, weather) -> None:
    await setup(hass, aioclient_mock, entry, weather)

    def value(name: str) -> str:
        return hass.states.get(name).state

    assert value("sensor.outpost_temperature") == "10.0"
    assert value("sensor.outpost_humidity") == "60"
    assert value("sensor.outpost_wind_gust") == "unknown"  # the source has none: not 0
    assert value("sensor.outpost_air_quality") == "38"
    assert value("sensor.outpost_alerts") == "1"
    assert (
        hass.states.get("sensor.outpost_alerts").attributes["alerts"][0]["title"] == "Wind Warning"
    )
    assert value("binary_sensor.outpost_severe_alert") == "on"
    assert value("binary_sensor.outpost_data_problem") == "off"
    # These are there, but off until someone wants them
    registry = er.async_get(hass)
    for name in ("pm2_5", "last_update"):
        item = registry.async_get(f"sensor.outpost_{name}")
        assert item.disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_no_alerts_source_is_not_zero_alerts(hass, aioclient_mock, entry, weather) -> None:
    weather["sources"]["alerts"] = None
    weather["alerts"] = []
    await setup(hass, aioclient_mock, entry, weather)
    assert hass.states.get("sensor.outpost_alerts").state == "unknown"
    assert hass.states.get("binary_sensor.outpost_severe_alert").state == "unknown"


async def test_an_older_outpost(hass, aioclient_mock, entry, weather) -> None:
    """Early versions wrote no hourly forecast, precipitation, or air quality."""
    for key in ("hourly", "air_quality"):
        del weather[key]
    del weather["sources"]["air_quality"]
    del weather["units"]["precipitation"]
    for day in weather["forecast"]:
        del day["precipitation"]
    await setup(hass, aioclient_mock, entry, weather)
    assert hass.states.get("weather.outpost").state == "partlycloudy"
    assert await forecast(hass, "hourly") == []
    assert len(await forecast(hass, "daily")) == 2
    assert hass.states.get("sensor.outpost_air_quality") is None


async def test_updates(hass, aioclient_mock, entry, weather, freezer) -> None:
    late = copy.deepcopy(weather)
    weather["air_quality"] = None
    await setup(hass, aioclient_mock, entry, weather)
    assert hass.states.get("sensor.outpost_air_quality") is None

    # Air quality arrives later, and the readings are old
    late["status"] = "degraded"
    late["current"]["temperature"] = 68
    await update(hass, aioclient_mock, freezer, json=late)
    assert hass.states.get("sensor.outpost_temperature").state == "20.0"
    assert hass.states.get("weather.outpost").attributes["temperature"] == 20.0
    assert hass.states.get("binary_sensor.outpost_data_problem").state == "on"
    assert hass.states.get("sensor.outpost_air_quality").state == "38"

    # Gone, without readings, and back
    await update(hass, aioclient_mock, freezer, exc=TimeoutError())
    assert hass.states.get("weather.outpost").state == "unavailable"
    await update(hass, aioclient_mock, freezer, json={**late, "status": "error"})
    assert hass.states.get("weather.outpost").state == "unavailable"
    await update(hass, aioclient_mock, freezer, json=late)
    assert hass.states.get("weather.outpost").state == "partlycloudy"


async def test_retry_and_unload(hass, aioclient_mock, entry, weather) -> None:
    aioclient_mock.get(WEATHER_URL, exc=TimeoutError())
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    aioclient_mock.clear_requests()
    aioclient_mock.get(WEATHER_URL, json=weather)
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass.states.get("weather.outpost").state == "unavailable"


async def test_diagnostics_have_no_location(hass, aioclient_mock, entry, weather) -> None:
    await setup(hass, aioclient_mock, entry, weather)
    text = str(await async_get_config_entry_diagnostics(hass, entry))
    for private in (
        "Cinder Flats",
        "10.0, 'longitude'",
        "America/Chicago",
        "outpost.test",
        "Wind Warning",
    ):
        assert private not in text
