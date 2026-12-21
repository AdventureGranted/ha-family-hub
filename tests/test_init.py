"""Tests for setting up and unloading the hub."""

import logging

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState

from .conftest import GET_URL


async def test_set_up_and_unload(hass, setup_hub):
    entry = await setup_hub()
    assert entry.state is ConfigEntryState.LOADED

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_hub_away_at_start_retries(hass, aioclient_mock, entry):
    aioclient_mock.get(GET_URL, exc=TimeoutError)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_rejected_key_at_start_starts_reauth(hass, aioclient_mock, entry):
    aioclient_mock.get(GET_URL, status=401)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]


async def test_revoked_key_starts_reauth(hass, aioclient_mock, setup_hub):
    entry = await setup_hub()
    assert hass.config_entries.flow.async_progress() == []

    aioclient_mock.clear_requests()
    aioclient_mock.get(GET_URL, status=401)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]
    assert flows[0]["context"]["entry_id"] == entry.entry_id


async def test_a_busy_hub_is_a_quiet_failed_refresh(hass, aioclient_mock, setup_hub, caplog):
    entry = await setup_hub()
    aioclient_mock.clear_requests()
    aioclient_mock.get(GET_URL, status=429, json={"error": {"message": "Wait a minute."}})
    await entry.runtime_data.async_refresh()

    assert entry.runtime_data.last_update_success is False
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert [r.getMessage() for r in errors] == ["Error fetching family_hub data: Wait a minute."]
    assert not any(r.exc_info for r in errors)
