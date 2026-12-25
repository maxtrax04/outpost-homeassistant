"""Whether there is a severe alert, and whether the data is old."""

from typing import override

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OutpostConfigEntry, OutpostCoordinator
from .entity import OutpostEntity, source_name

PARALLEL_UPDATES = 0
SERIOUS = ("severe", "extreme")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OutpostConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities([OutpostSevereAlert(coordinator), OutpostDataProblem(coordinator)])


class OutpostSevereAlert(OutpostEntity, BinarySensorEntity):
    """On while there is a severe or extreme alert."""

    _attr_translation_key = "severe_alert"
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator: OutpostCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "severe_alert")

    @property
    @override
    def is_on(self) -> bool | None:
        """Return None when no source reports alerts here."""
        data = self.coordinator.data
        if source_name(data, "alerts") is None:
            return None
        return any(alert.get("severity") in SERIOUS for alert in data.get("alerts") or [])


class OutpostDataProblem(OutpostEntity, BinarySensorEntity):
    """On while Outpost can't update and shows its last good (or partial) data."""

    _attr_translation_key = "data_problem"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: OutpostCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "data_problem")

    @property
    @override
    def is_on(self) -> bool:
        """Return whether the data is not fully up to date."""
        return self.coordinator.data.get("status") != "ok"
