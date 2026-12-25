"""The weather entity, with daily and hourly forecasts."""

from datetime import date, datetime, time
from typing import Any, override

from homeassistant.components.weather import (
    ATTR_CONDITION_CLEAR_NIGHT,
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_FOG,
    ATTR_CONDITION_LIGHTNING_RAINY,
    ATTR_CONDITION_PARTLYCLOUDY,
    ATTR_CONDITION_RAINY,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SNOWY_RAINY,
    ATTR_CONDITION_SUNNY,
    ATTR_CONDITION_WINDY,
    Forecast,
    SingleCoordinatorWeatherEntity,
    WeatherEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import OutpostConfigEntry, OutpostCoordinator
from .entity import device_info, source_name

PARALLEL_UPDATES = 0

# Outpost's icon names as Home Assistant's conditions. Others (such as "unknown") have none.
CONDITIONS = {
    "sunny": ATTR_CONDITION_SUNNY,
    "clear-night": ATTR_CONDITION_CLEAR_NIGHT,
    "partly-cloudy": ATTR_CONDITION_PARTLYCLOUDY,
    "partly-cloudy-night": ATTR_CONDITION_PARTLYCLOUDY,
    "cloudy": ATTR_CONDITION_CLOUDY,
    "fog": ATTR_CONDITION_FOG,
    "drizzle": ATTR_CONDITION_RAINY,
    "rain": ATTR_CONDITION_RAINY,
    "sleet": ATTR_CONDITION_SNOWY_RAINY,
    "snow": ATTR_CONDITION_SNOWY,
    "storm": ATTR_CONDITION_LIGHTNING_RAINY,
    "wind": ATTR_CONDITION_WINDY,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OutpostConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the weather entity."""
    async_add_entities([OutpostWeather(entry.runtime_data)])


class OutpostWeather(SingleCoordinatorWeatherEntity[OutpostCoordinator]):
    """Outpost's current conditions and forecasts."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = (
        WeatherEntityFeature.FORECAST_DAILY | WeatherEntityFeature.FORECAST_HOURLY
    )

    def __init__(self, coordinator: OutpostCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_unique_id = coordinator.config_entry.entry_id
        self._attr_device_info = device_info(coordinator)
        self._read()

    def _read(self) -> None:
        """Take the current conditions from the newest data."""
        data = self.coordinator.data
        units = data["units"]
        current = data["current"]
        self._attr_native_temperature_unit = units["temperature"]
        self._attr_native_pressure_unit = units["pressure"]
        self._attr_native_wind_speed_unit = units["speed"]
        self._attr_native_visibility_unit = units["distance"]
        # Added in Outpost 0.8.0; before that there are no amounts either
        self._attr_native_precipitation_unit = units.get("precipitation")

        self._attr_condition = CONDITIONS.get(current.get("icon"))
        self._attr_native_temperature = current.get("temperature")
        self._attr_native_apparent_temperature = current.get("feels_like")
        self._attr_native_dew_point = current.get("dew_point")
        self._attr_humidity = current.get("humidity")
        self._attr_native_pressure = current.get("pressure")
        self._attr_native_wind_speed = current.get("wind_speed")
        self._attr_native_wind_gust_speed = current.get("wind_gust")
        self._attr_wind_bearing = current.get("wind_direction")
        self._attr_native_visibility = current.get("visibility")
        self._attr_uv_index = current.get("uv_index")
        # Open-Meteo and MET Norway require credit
        self._attr_attribution = source_name(data, "weather")

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        if self.coordinator.last_update_success:
            self._read()
        super()._handle_coordinator_update()

    @callback
    @override
    def _async_forecast_daily(self) -> list[Forecast] | None:
        """Return the days. Each starts at midnight at the location."""
        zone = self.coordinator.location_zone
        return [
            Forecast(
                datetime=datetime.combine(date.fromisoformat(day["day"]), time(), zone)
                .astimezone(dt_util.UTC)
                .isoformat(),
                condition=CONDITIONS.get(day.get("icon")),
                native_temperature=day.get("high"),
                native_templow=day.get("low"),
                precipitation_probability=day.get("precipitation_chance"),
                native_precipitation=day.get("precipitation"),
                uv_index=day.get("uv_index"),
            )
            for day in self.coordinator.data.get("forecast") or []
        ]

    @callback
    @override
    def _async_forecast_hourly(self) -> list[Forecast] | None:
        """Return the hours that are not over (old data can have some that are)."""
        now = dt_util.utcnow()
        return [
            Forecast(
                datetime=hour["time"],
                condition=CONDITIONS.get(hour.get("icon")),
                native_temperature=hour.get("temperature"),
                precipitation_probability=hour.get("precipitation_chance"),
                native_precipitation=hour.get("precipitation"),
                native_wind_speed=hour.get("wind_speed"),
                wind_bearing=hour.get("wind_direction"),
            )
            for hour in self.coordinator.data.get("hourly") or []
            if not _is_over(hour, now)
        ]


def _is_over(hour: dict[str, Any], now: datetime) -> bool:
    """Return whether an hourly entry has ended (entries can be 3 hours long)."""
    if end := dt_util.parse_datetime(hour.get("end") or ""):
        return end <= now
    start = dt_util.parse_datetime(hour["time"])
    return start is None or (now - start).total_seconds() >= 3600
