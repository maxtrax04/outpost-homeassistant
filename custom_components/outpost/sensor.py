"""Sensors for the current readings, air quality, and alerts."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import DEGREE, PERCENTAGE, EntityCategory, UnitOfDensity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import OutpostConfigEntry, OutpostCoordinator
from .entity import OutpostEntity, source_name

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class OutpostSensorDescription(SensorEntityDescription):
    """Where a sensor's value and unit are in weather.json."""

    value: Callable[[dict[str, Any]], float | datetime | None]
    unit: str | None = None  # a key of "units", for readings that can be imperial or metric
    source: str = "weather"


def _current(
    key: str,
    device_class: SensorDeviceClass | None = None,
    unit: str | None = None,
    **extra: Any,
) -> OutpostSensorDescription:
    extra.setdefault("state_class", SensorStateClass.MEASUREMENT)
    return OutpostSensorDescription(
        key=key,
        translation_key=key,
        device_class=device_class,
        unit=unit,
        value=lambda data: data["current"].get(key),
        **extra,
    )


def _pollutant(key: str, device_class: SensorDeviceClass) -> OutpostSensorDescription:
    return OutpostSensorDescription(
        key=key,
        translation_key=key,
        device_class=device_class,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        entity_registry_enabled_default=False,
        source="air_quality",
        value=lambda data: (data.get("air_quality") or {}).get(key),
    )


READINGS = (
    _current("temperature", SensorDeviceClass.TEMPERATURE, "temperature"),
    _current("feels_like", SensorDeviceClass.TEMPERATURE, "temperature"),
    _current("dew_point", SensorDeviceClass.TEMPERATURE, "temperature"),
    _current("humidity", SensorDeviceClass.HUMIDITY, native_unit_of_measurement=PERCENTAGE),
    _current("wind_speed", SensorDeviceClass.WIND_SPEED, "speed"),
    _current("wind_gust", SensorDeviceClass.WIND_SPEED, "speed"),
    _current(
        "wind_direction",
        SensorDeviceClass.WIND_DIRECTION,
        native_unit_of_measurement=DEGREE,
        state_class=SensorStateClass.MEASUREMENT_ANGLE,
    ),
    _current("pressure", SensorDeviceClass.ATMOSPHERIC_PRESSURE, "pressure"),
    _current("visibility", SensorDeviceClass.DISTANCE, "distance"),
    _current("uv_index"),
    OutpostSensorDescription(
        key="generated_at",
        translation_key="generated_at",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        # It changes with every update, which fills the activity log
        entity_registry_enabled_default=False,
        value=lambda data: dt_util.parse_datetime(data.get("generated_at") or ""),
    ),
)

POLLUTANTS = (
    _pollutant("pm2_5", SensorDeviceClass.PM25),
    _pollutant("pm10", SensorDeviceClass.PM10),
    _pollutant("ozone", SensorDeviceClass.OZONE),
    _pollutant("nitrogen_dioxide", SensorDeviceClass.NITROGEN_DIOXIDE),
    _pollutant("sulphur_dioxide", SensorDeviceClass.SULPHUR_DIOXIDE),
    _pollutant("carbon_monoxide", SensorDeviceClass.CO),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OutpostConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(OutpostSensor(coordinator, item) for item in READINGS)
    async_add_entities([OutpostAlerts(coordinator)])

    # Air quality can be off in Outpost, or arrive later than the weather: add it when there is some
    added = False

    def add_air_quality() -> None:
        nonlocal added
        if added or not coordinator.data.get("air_quality"):
            return
        added = True
        async_add_entities([OutpostAirQuality(coordinator)])
        async_add_entities(OutpostSensor(coordinator, item) for item in POLLUTANTS)

    add_air_quality()
    entry.async_on_unload(coordinator.async_add_listener(add_air_quality))


class OutpostSensor(OutpostEntity, SensorEntity):
    """One reading."""

    entity_description: OutpostSensorDescription

    def __init__(
        self, coordinator: OutpostCoordinator, description: OutpostSensorDescription
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    @override
    def native_value(self) -> float | datetime | None:
        """Return the reading; None when the weather source has none."""
        return self.entity_description.value(self.coordinator.data)

    @property
    @override
    def native_unit_of_measurement(self) -> str | None:
        """Return the unit Outpost uses."""
        if unit := self.entity_description.unit:
            return self.coordinator.data["units"][unit]
        return self.entity_description.native_unit_of_measurement

    @property
    @override
    def attribution(self) -> str | None:
        """Credit the source."""
        return source_name(self.coordinator.data, self.entity_description.source)


class OutpostAirQuality(OutpostEntity, SensorEntity):
    """The air quality index, on the scale Outpost shows (US or European)."""

    _attr_translation_key = "air_quality"
    _attr_device_class = SensorDeviceClass.AQI
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: OutpostCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "air_quality")

    @property
    def _air(self) -> dict[str, Any]:
        return self.coordinator.data.get("air_quality") or {}

    @property
    @override
    def native_value(self) -> float | None:
        """Return the index."""
        return self._air.get("index")

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Say what the number means."""
        return {
            "scale": self._air.get("scale"),
            "category": self._air.get("category"),
            "pollen": self._air.get("pollen"),
        }

    @property
    @override
    def attribution(self) -> str | None:
        """Credit the source."""
        return source_name(self.coordinator.data, "air_quality")


class OutpostAlerts(OutpostEntity, SensorEntity):
    """How many official alerts there are, with the alerts as an attribute."""

    _attr_translation_key = "alerts"
    _attr_state_class = SensorStateClass.MEASUREMENT
    # Alert texts can be long; keep them out of the database
    _unrecorded_attributes = frozenset({"alerts"})

    def __init__(self, coordinator: OutpostCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "alerts")

    @property
    @override
    def native_value(self) -> int | None:
        """Return the count; None when no source reports alerts here, which is not the same as 0."""
        if source_name(self.coordinator.data, "alerts") is None:
            return None
        return len(self.coordinator.data.get("alerts") or [])

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the alerts, most serious first."""
        keys = ("title", "severity", "onset", "expires", "description", "uri")
        return {
            "alerts": [
                {key: alert.get(key) for key in keys}
                for alert in self.coordinator.data.get("alerts") or []
            ]
        }

    @property
    @override
    def attribution(self) -> str | None:
        """Credit the source."""
        return source_name(self.coordinator.data, "alerts")
