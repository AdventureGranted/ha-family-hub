"""Shared test setup."""

import copy

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.family_hub.const import CONF_KEY, CONF_URL, DOMAIN

from .fixtures import KEY, STATE, URL

GET_URL = f"{URL}/api/integration"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load custom_components/ in every test."""
    yield


@pytest.fixture
def state():
    """A copy of the hub's answer that a test may change."""
    return copy.deepcopy(STATE)


@pytest.fixture
def entry(hass):
    """The Parkers' hub, added but not set up."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="house-1",
        title="The Parkers",
        data={CONF_URL: URL, CONF_KEY: KEY},
    )
    config_entry.add_to_hass(hass)
    return config_entry


@pytest.fixture
def setup_hub(hass, aioclient_mock, entry, state):
    """Set up the entry with the hub answering `state`."""

    async def _setup():
        aioclient_mock.get(GET_URL, json={"data": state})
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        return entry

    return _setup
