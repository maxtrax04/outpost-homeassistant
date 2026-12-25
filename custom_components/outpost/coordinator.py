"""Polls Outpost for its weather."""

from datetime import tzinfo
from typing import Any, override

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .client import OutpostError, fetch_weather
from .const import DOMAIN, LOGGER, SCAN_INTERVAL

type OutpostConfigEntry = ConfigEntry[OutpostCoordinator]


class OutpostCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """The newest weather.json."""

    config_entry: OutpostConfigEntry

    def __init__(self, hass: HomeAssistant, entry: OutpostConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass, LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL
        )
        self.url: str = entry.data[CONF_URL]
        # The location's time zone, which the forecast's days are in
        self.location_zone: tzinfo = dt_util.get_default_time_zone()

    @override
    async def _async_update_data(self) -> dict[str, Any]:
        try:
            data = await fetch_weather(async_get_clientsession(self.hass), self.url)
        except OutpostError as error:
            raise UpdateFailed(str(error)) from error
        # "error" is a file without readings; "degraded" still has the last good ones
        if data.get("status") == "error":
            raise UpdateFailed("Outpost has no weather data")

        zone = None
        if name := data.get("timezone"):
            zone = await dt_util.async_get_time_zone(name)
        self.location_zone = zone or dt_util.get_default_time_zone()
        return data
