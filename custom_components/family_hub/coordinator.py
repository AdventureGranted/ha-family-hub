"""Keeps one copy of the hub's state, fetched every SCAN_INTERVAL."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import FamilyHubAuthError, FamilyHubClient, FamilyHubConnectionError, HubState
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type FamilyHubConfigEntry = ConfigEntry[FamilyHubCoordinator]


class FamilyHubCoordinator(DataUpdateCoordinator[HubState]):
    """Fetches the hub's lists for one household."""

    config_entry: FamilyHubConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: FamilyHubConfigEntry, client: FamilyHubClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> HubState:
        try:
            return await self.client.state()
        except FamilyHubAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FamilyHubConnectionError as err:
            raise UpdateFailed(str(err)) from err
