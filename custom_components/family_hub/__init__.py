"""Family Hub: the household's chores and lists in Home Assistant."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FamilyHubClient
from .const import CONF_KEY, CONF_URL, DOMAIN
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
    _remove_household_device(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _remove_household_device(hass: HomeAssistant, entry: FamilyHubConfigEntry) -> None:
    """Version 0.1.0 put every list on a device named after the household.

    Removing a device also removes the entities that this entry attached to it,
    so detach them first. They keep their entity ids and any customisations.
    """
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    if device is None:
        return
    entity_registry = er.async_get(hass)
    for reg_entry in er.async_entries_for_device(
        entity_registry, device.id, include_disabled_entities=True
    ):
        entity_registry.async_update_entity(reg_entry.entity_id, device_id=None)
    device_registry.async_remove_device(device.id)


async def async_unload_entry(hass: HomeAssistant, entry: FamilyHubConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
