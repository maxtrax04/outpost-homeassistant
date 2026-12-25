"""What every Outpost entity shares."""

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import OutpostCoordinator


def device_info(coordinator: OutpostCoordinator) -> DeviceInfo:
    """Return the one device all of a server's entities belong to."""
    return DeviceInfo(
        entry_type=DeviceEntryType.SERVICE,
        identifiers={(DOMAIN, coordinator.config_entry.entry_id)},
        name="Outpost",
        manufacturer="Outpost",
        sw_version=coordinator.data.get("version"),
        configuration_url=coordinator.url,
    )


def source_name(data: dict[str, Any], kind: str) -> str | None:
    """Return who a kind of data (weather, alerts, air_quality) came from."""
    return ((data.get("sources") or {}).get(kind) or {}).get("name")


class OutpostEntity(CoordinatorEntity[OutpostCoordinator]):
    """A sensor made from weather.json."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: OutpostCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = device_info(coordinator)
