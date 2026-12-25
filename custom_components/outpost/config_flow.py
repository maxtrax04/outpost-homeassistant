"""Adds an Outpost server by its address."""

from typing import Any, override

import probatio

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import (
    OutpostError,
    OutpostNotFound,
    OutpostTooOld,
    OutpostUnsupported,
    fetch_weather,
    normalize_url,
)
from .const import DOMAIN


class OutpostConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the address, and check that Outpost answers there."""

    async def _check(self, text: str) -> tuple[str, str, dict[str, str]]:
        """Return the address, the location's name, and any errors."""
        try:
            url = normalize_url(text)
        except ValueError:
            return text, "", {CONF_URL: "invalid_url"}
        try:
            data = await fetch_weather(async_get_clientsession(self.hass), url)
        except OutpostNotFound:
            return url, "", {"base": "not_outpost"}
        except OutpostTooOld:
            return url, "", {"base": "too_old"}
        except OutpostUnsupported:
            return url, "", {"base": "unsupported"}
        except OutpostError:
            return url, "", {"base": "cannot_connect"}
        return url, data.get("location") or "", {}

    def _form(self, step: str, address: str, errors: dict[str, str]) -> ConfigFlowResult:
        schema = probatio.Schema({probatio.Required(CONF_URL): str})
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(schema, {CONF_URL: address}),
            errors=errors,
            description_placeholders={"example": "http://outpost.local:8088"},
        )

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Add a server."""
        if user_input is None:
            return self._form("user", "", {})
        url, location, errors = await self._check(user_input[CONF_URL])
        if errors:
            return self._form("user", user_input[CONF_URL], errors)
        self._async_abort_entries_match({CONF_URL: url})
        title = f"Outpost {location}".strip()
        return self.async_create_entry(title=title, data={CONF_URL: url})

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change a server's address."""
        entry = self._get_reconfigure_entry()
        if user_input is None:
            return self._form("reconfigure", entry.data[CONF_URL], {})
        url, _, errors = await self._check(user_input[CONF_URL])
        if errors:
            return self._form("reconfigure", user_input[CONF_URL], errors)
        if url != entry.data[CONF_URL]:
            self._async_abort_entries_match({CONF_URL: url})
        return self.async_update_reload_and_abort(entry, data={CONF_URL: url})
