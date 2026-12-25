"""Diagnostics to attach to an issue, without the address or the location."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .coordinator import OutpostConfigEntry

# Alerts name the area they are for, and last_error can quote an address
TO_REDACT = {"location", "coordinates", "timezone", "alerts", "last_error"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: OutpostConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    return {
        "last_update_success": coordinator.last_update_success,
        "weather": async_redact_data(coordinator.data, TO_REDACT),
    }
