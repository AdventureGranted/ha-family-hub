"""Family Hub: the household's chores and lists in Home Assistant."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FamilyHubClient
from .const import CONF_KEY, CONF_URL
from .coordinator import FamilyHubConfigEntry, FamilyHubCoordinator

PLATFORMS: list[Platform] = [Platform.TODO]


async def async_setup_entry(hass: HomeAssistant, entry: FamilyHubConfigEntry) -> bool:
    """Set up Family Hub from a config entry."""
    client = FamilyHubClient(
        async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_KEY]
    )
    coordinator = FamilyHubCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FamilyHubConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
