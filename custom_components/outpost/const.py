"""Constants for the Outpost integration."""

from datetime import timedelta
import logging

DOMAIN = "outpost"
LOGGER = logging.getLogger(__package__)

# Outpost writes the file by itself, so reading it often sends nothing to the weather services
SCAN_INTERVAL = timedelta(seconds=60)

# The weather.json format this integration reads (docs/data-format.md in the Outpost repository)
SCHEMA_VERSION = 1
