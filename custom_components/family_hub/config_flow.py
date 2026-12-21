"""Add the hub in Home Assistant, and give it a new key when asked."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .api import (
    FamilyHubAuthError,
    FamilyHubClient,
    FamilyHubConnectionError,
    FamilyHubRefusedError,
    HubState,
    normalize_url,
)
from .const import CONF_KEY, CONF_URL, DOMAIN

_LOGGER = logging.getLogger(__name__)

KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class FamilyHubConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow for Family Hub."""

    VERSION = 1

    async def _check(self, url: str, key: str) -> tuple[HubState | None, dict[str, str]]:
        """Ask the hub who it is. Returns its state, or the error to show."""
        client = FamilyHubClient(async_get_clientsession(self.hass), url, key)
        try:
            return await client.state(), {}
        except FamilyHubAuthError:
            return None, {"base": "invalid_auth"}
        except FamilyHubConnectionError:
            return None, {"base": "cannot_connect"}
        except FamilyHubRefusedError:
            return None, {"base": "not_a_hub"}
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Unexpected error talking to the hub")
            return None, {"base": "unknown"}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the hub's address and a key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            url = normalize_url(user_input[CONF_URL])
            state, errors = await self._check(url, user_input[CONF_KEY])
            if state is not None:
                await self.async_set_unique_id(state.household_id)
                self._abort_if_unique_id_configured(
                    updates={CONF_URL: url, CONF_KEY: user_input[CONF_KEY]}
                )
                return self.async_create_entry(
                    title=state.household,
                    data={CONF_URL: url, CONF_KEY: user_input[CONF_KEY]},
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_URL, default=(user_input or {}).get(CONF_URL, "")): str,
                    vol.Required(CONF_KEY): KEY_SELECTOR,
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The hub stopped accepting the key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new key; the address stays."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            state, errors = await self._check(entry.data[CONF_URL], user_input[CONF_KEY])
            if state is not None:
                await self.async_set_unique_id(state.household_id)
                self._abort_if_unique_id_mismatch(reason="wrong_hub")
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_KEY: user_input[CONF_KEY]}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_KEY): KEY_SELECTOR}),
            errors=errors,
        )
