"""Addresses as people type them."""

import pytest

from custom_components.outpost.client import normalize_url


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("outpost.local:8088", "http://outpost.local:8088"),
        (" http://outpost.local:8088/ ", "http://outpost.local:8088"),
        ("http://10.0.0.5:8088/?theme=ink&fit=on", "http://10.0.0.5:8088"),
        ("https://example.com/outpost/index.html#x", "https://example.com/outpost"),
    ],
)
def test_normalize(text: str, expected: str) -> None:
    assert normalize_url(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "ftp://outpost.local", "http://", "http://a:port"])
def test_not_an_address(text: str) -> None:
    with pytest.raises(ValueError):
        normalize_url(text)
