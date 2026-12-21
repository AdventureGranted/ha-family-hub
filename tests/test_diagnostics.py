"""Diagnostics hold counts and nothing that names the household."""

import json

from custom_components.family_hub.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .fixtures import KEY, URL


async def test_diagnostics_hold_no_names_or_key(hass, setup_hub):
    entry = await setup_hub()

    result = await async_get_config_entry_diagnostics(hass, entry)
    dump = json.dumps(result)

    for secret in ("Alex", "Sam", "Brush teeth", "Parkers", KEY, URL, "house-1"):
        assert secret not in dump
    assert result["revision"] == 7
    assert result["day"] == "2027-01-01"
    assert result["part"] == "MORNING"
    assert result["lists"] == [
        {"kind": "ADULT", "items": 2, "done": 1},
        {"kind": "CHILD", "items": 0, "done": 0},
        {"kind": "GROUP", "items": 1, "done": 0},
    ]
    assert result["entry"] == {"url": "**REDACTED**", "key": "**REDACTED**"}
