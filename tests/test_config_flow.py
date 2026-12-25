"""Adding a server, and changing its address."""

import aiohttp
import pytest

from custom_components.outpost.const import DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from .conftest import URL, WEATHER_URL


async def start(hass):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})


async def test_add(hass, aioclient_mock, weather) -> None:
    aioclient_mock.get(WEATHER_URL, json=weather)
    form = await start(hass)
    assert form["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"url": "outpost.test:8088/?theme=ink"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Outpost Cinder Flats"
    assert result["data"] == {"url": URL}


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ({"exc": aiohttp.ClientConnectionError()}, "cannot_connect"),
        ({"exc": TimeoutError()}, "cannot_connect"),
        ({"status": 500}, "cannot_connect"),
        ({"status": 404}, "not_outpost"),
        ({"text": "<html>"}, "not_outpost"),
        ({"json": []}, "not_outpost"),
        ({"json": {"app": "Outpost", "version": "0.5.0"}}, "too_old"),
        ({"json": {"app": "Outpost", "schema_version": 2}}, "unsupported"),
    ],
)
async def test_errors_can_be_corrected(hass, aioclient_mock, weather, answer, error) -> None:
    aioclient_mock.get(WEATHER_URL, **answer)
    form = await start(hass)
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {"url": URL})
    assert result["errors"] == {"base": error}

    aioclient_mock.clear_requests()
    aioclient_mock.get(WEATHER_URL, json=weather)
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {"url": URL})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_bad_address(hass) -> None:
    form = await start(hass)
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {"url": "ftp://x"})
    assert result["errors"] == {"url": "invalid_url"}


async def test_only_once(hass, aioclient_mock, weather, entry) -> None:
    aioclient_mock.get(WEATHER_URL, json=weather)
    form = await start(hass)
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {"url": URL + "/"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reconfigure(hass, aioclient_mock, weather, entry) -> None:
    aioclient_mock.get("http://moved.test/data/weather.json", json=weather)
    form = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {"url": "moved.test"})
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {"url": "http://moved.test"}
    await hass.async_block_till_done()
