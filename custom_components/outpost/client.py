"""Reads weather.json from an Outpost server."""

from typing import Any

import aiohttp
from yarl import URL

from .const import SCHEMA_VERSION

TIMEOUT = aiohttp.ClientTimeout(total=10)


class OutpostError(Exception):
    """Outpost could not be read."""


class OutpostNotFound(OutpostError):
    """Something answered, but it is not Outpost."""


class OutpostTooOld(OutpostError):
    """An Outpost from before 0.6.0, whose weather.json has no format version."""


class OutpostUnsupported(OutpostError):
    """An Outpost whose weather.json format this integration does not know."""


def normalize_url(text: str) -> str:
    """Return the server's address as scheme://host[:port][/path], or raise ValueError.

    What people paste is often the dashboard's address, so options such as ?theme= go.
    """
    text = text.strip()
    if "://" not in text:
        text = f"http://{text}"
    url = URL(text)
    if url.scheme not in ("http", "https") or not url.host:
        raise ValueError("not a web address")
    path = url.path.removesuffix("/index.html").rstrip("/")
    return str(url.with_path(path).with_query(None).with_fragment(None)).rstrip("/")


async def fetch_weather(session: aiohttp.ClientSession, url: str) -> dict[str, Any]:
    """Return the server's weather.json, checked to be a format this integration reads."""
    try:
        async with session.get(f"{url}/data/weather.json", timeout=TIMEOUT) as response:
            if response.status == 404:
                raise OutpostNotFound("no weather.json at this address")
            response.raise_for_status()
            data = await response.json(content_type=None)
    except (TimeoutError, aiohttp.ClientError) as error:
        raise OutpostError(f"cannot reach Outpost ({type(error).__name__})") from error
    except ValueError as error:
        raise OutpostNotFound("the answer is not weather.json") from error

    if not isinstance(data, dict) or data.get("app") != "Outpost":
        raise OutpostNotFound("the answer is not from Outpost")
    if data.get("schema_version") is None:
        raise OutpostTooOld("Outpost is older than 0.6.0")
    if data["schema_version"] != SCHEMA_VERSION:
        raise OutpostUnsupported(f"weather.json format {data['schema_version']} is not supported")
    return data
