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


async def test_diagnostics_work_when_setup_failed(hass, aioclient_mock, entry):
    aioclient_mock.get(f"{URL}/api/integration", exc=TimeoutError)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await async_get_config_entry_diagnostics(hass, entry)
    dump = json.dumps(result)

    assert result["state"] == "setup_retry"
    assert result["entry"] == {"url": "**REDACTED**", "key": "**REDACTED**"}
    assert "lists" not in result
    for secret in ("Alex", "Sam", "Parkers", KEY, URL, "house-1"):
        assert secret not in dump


async def test_diagnostics_name_the_last_error_by_class_only(hass, aioclient_mock, setup_hub):
    entry = await setup_hub()
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"{URL}/api/integration", status=429, json={"error": {"message": "Secret words"}}
    )
    await entry.runtime_data.async_refresh()

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result["state"] == "loaded"
    assert result["last_update_success"] is False
    assert result["last_error"] == "UpdateFailed"
    assert "Secret words" not in json.dumps(result)
    assert result["revision"] == 7
